<?php

// Integration driver for the PHP SDK and the Laravel package. See integration/README.md.
//
//     php driver.php <requests.jsonl> <answers.jsonl> <vendor/autoload.php> [mode] [bootstrap/app.php]
//
// sdk      the PHP SDK's static methods (the default)
// service  the Laravel package's GeoService, resolved from a Laravel application
// facade   the Laravel package's Geo facade
// cached   GeoService with the result cache on for every operation, each request
//          made twice so that the second answer is the one read back from the cache
// app      the Geo facade inside a real Laravel application (give its
//          bootstrap/app.php): the package is found by Laravel's own discovery
//
// The first three Laravel modes use a minimal application made by Orchestra
// Testbench, which the Laravel package installs for its own tests.
//
// strict_types is on, as it is in the SDKs' own tests: a value of the wrong type
// is a TypeError here instead of being converted.

declare(strict_types=1);

[, $requests, $answers, $autoload] = $argv;
$mode = $argv[4] ?? 'sdk';
require $autoload;

use TanzaniaDevKit\TanzaniaGeo\DatasetInfo;
use TanzaniaDevKit\TanzaniaGeo\Exception\AmbiguousNameException;
use TanzaniaDevKit\TanzaniaGeo\Location;
use TanzaniaDevKit\TanzaniaGeo\TanzaniaGeo;

$service = null;
if ($mode === 'app') {
    $app = require $argv[5];
    $app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap();
} elseif ($mode !== 'sdk') {
    $app = Orchestra\Testbench\Foundation\Application::create(options: ['extra' => [
        'providers' => [TanzaniaDevKit\LaravelGeo\GeoServiceProvider::class],
        'aliases' => ['Geo' => TanzaniaDevKit\LaravelGeo\Facades\Geo::class],
    ]]);
    if ($mode === 'cached') {
        $app['config']->set('cache.stores.integration', ['driver' => 'array', 'serialize' => true]);
        $app['config']->set('tanzania-geo.cache', [
            'enabled' => true, 'store' => 'integration', 'ttl' => 600,
            'prefix' => 'tanzania-geo', 'scope' => 'all',
        ]);
    }
    $service = $app->make(TanzaniaDevKit\LaravelGeo\GeoService::class);
}

/** getWardsByDistrict in the SDK is wardsByDistrict in the Laravel package. */
$laravelName = static fn (string $sdk): string => str_starts_with($sdk, 'get') ? lcfirst(substr($sdk, 3)) : $sdk;

$record = static fn (Location $r): array => [
    $r->id, $r->name, $r->level, $r->countryCode, $r->parentId,
    property_exists($r, 'districtId') ? $r->districtId : null,
    property_exists($r, 'regionId') ? $r->regionId : null,
];

$call = static function (string $op, array $args) use ($mode, $service, $laravelName): mixed {
    $method = lcfirst(str_replace('_', '', ucwords($op, '_')));
    $named = array_intersect_key($args, ['within' => 1, 'limit' => 1, 'fuzzy' => 1]);
    $positional = array_values(array_diff_key($args, $named));

    return match ($mode) {
        'sdk' => TanzaniaGeo::$method(...$positional, ...$named),
        'facade', 'app' => TanzaniaDevKit\LaravelGeo\Facades\Geo::{$laravelName($method)}(...$positional, ...$named),
        default => $service->{$laravelName($method)}(...$positional, ...$named),
    };
};

$answer = static function (string $op, array $args) use ($call, $record): array {
    try {
        $result = $call($op, $args);
    } catch (AmbiguousNameException $e) {
        return ['error' => 'ambiguous_name', 'records' => array_map($record, $e->matches)];
    } catch (InvalidArgumentException|TypeError) {
        return ['error' => 'invalid_argument'];
    }

    return match (true) {
        $result instanceof DatasetInfo => ['info' => [
            'dataset_version' => $result->datasetVersion,
            'schema_version' => $result->schemaVersion,
            'contract_version' => $result->contractVersion,
            'country_code' => $result->countryCode,
            'record_counts' => [
                'regions' => $result->recordCounts['regions'],
                'districts' => $result->recordCounts['districts'],
                'wards' => $result->recordCounts['wards'],
            ],
        ]],
        $result === null => ['none' => true],
        is_string($result) => ['value' => $result],
        is_array($result) => ['records' => array_map($record, $result)],
        default => ['record' => $record($result)],
    };
};

$in = fopen($requests, 'r');
$out = fopen($answers, 'w');
$flags = JSON_THROW_ON_ERROR | JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES;
while (($line = fgets($in)) !== false) {
    if (trim($line) === '') {
        continue;
    }
    $request = json_decode($line, true, flags: JSON_THROW_ON_ERROR);
    $result = $answer($request['op'], $request['args']);
    if ($mode === 'cached') {
        $result = $answer($request['op'], $request['args']);
    }
    fwrite($out, json_encode($result, $flags) . "\n");
}
fclose($out);
