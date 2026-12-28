// Integration driver for the Dart SDK. See integration/README.md.
//
//     dart --packages=<tanzania-geo-dart>/.dart_tool/package_config.json \
//         driver.dart <requests.jsonl> <answers.jsonl>
//
// Reads one request per line, calls the SDK, writes one normalised answer per line.
//
// Dart is statically typed: `limit: 1.5` does not compile. A request whose
// `limit` is not an integer is therefore answered `invalid_argument` here
// without a call, which is what the API contract asks of a typed language.

import 'dart:convert';
import 'dart:io';

import 'package:tanzania_geo/tanzania_geo.dart';

List<Object?> record(Location r) => [
      r.id,
      r.name,
      r.level.name,
      r.countryCode,
      r.parentId,
      switch (r) { Ward(:final districtId) => districtId, _ => null },
      switch (r) {
        Ward(:final regionId) => regionId,
        District(:final regionId) => regionId,
        Region() => null,
      },
    ];

class _InvalidArgument implements Exception {}

Object? call(String op, Map<String, Object?> args) {
  String text(String key) => args[key]! as String;
  final within = args['within'] as String?;
  final fuzzy = (args['fuzzy'] as bool?) ?? false;
  final rawLimit = args['limit'];
  if (rawLimit != null && rawLimit is! int) throw _InvalidArgument();
  final limit = rawLimit as int?;

  return switch (op) {
    'get_regions' => TanzaniaGeo.getRegions(),
    'get_districts' => TanzaniaGeo.getDistricts(),
    'get_wards' => TanzaniaGeo.getWards(),
    'get_all_locations' => TanzaniaGeo.getAllLocations(),
    'get_region_by_id' => TanzaniaGeo.getRegionById(text('id')),
    'get_district_by_id' => TanzaniaGeo.getDistrictById(text('id')),
    'get_ward_by_id' => TanzaniaGeo.getWardById(text('id')),
    'get_location_by_id' => TanzaniaGeo.getLocationById(text('id')),
    'get_region_by_name' => TanzaniaGeo.getRegionByName(text('name')),
    'get_district_by_name' =>
      TanzaniaGeo.getDistrictByName(text('name'), within: within),
    'get_ward_by_name' =>
      TanzaniaGeo.getWardByName(text('name'), within: within),
    'get_districts_by_region' =>
      TanzaniaGeo.getDistrictsByRegion(text('region_id')),
    'get_wards_by_district' =>
      TanzaniaGeo.getWardsByDistrict(text('district_id')),
    'get_wards_by_region' => TanzaniaGeo.getWardsByRegion(text('region_id')),
    'get_parent' => TanzaniaGeo.getParent(text('id')),
    'get_children' => TanzaniaGeo.getChildren(text('id')),
    'get_location_hierarchy' => TanzaniaGeo.getLocationHierarchy(text('id')),
    'search_regions' => TanzaniaGeo.searchRegions(text('query'),
        within: within, limit: limit, fuzzy: fuzzy),
    'search_districts' => TanzaniaGeo.searchDistricts(text('query'),
        within: within, limit: limit, fuzzy: fuzzy),
    'search_wards' => TanzaniaGeo.searchWards(text('query'),
        within: within, limit: limit, fuzzy: fuzzy),
    'search_locations' => TanzaniaGeo.searchLocations(text('query'),
        within: within, limit: limit, fuzzy: fuzzy),
    'search_key' => TanzaniaGeo.searchKey(text('value')),
    'get_dataset_info' => TanzaniaGeo.getDatasetInfo(),
    _ => throw StateError('unknown operation $op'),
  };
}

Map<String, Object?> answer(String op, Map<String, Object?> args) {
  final Object? result;
  try {
    result = call(op, args);
  } on AmbiguousNameException catch (e) {
    return {
      'error': 'ambiguous_name',
      'records': [for (final match in e.matches) record(match)],
    };
  } on ArgumentError {
    return {'error': 'invalid_argument'};
  } on _InvalidArgument {
    return {'error': 'invalid_argument'};
  }
  return switch (result) {
    null => {'none': true},
    final String value => {'value': value},
    final DatasetInfo info => {
        'info': {
          'dataset_version': info.datasetVersion,
          'schema_version': info.schemaVersion,
          'contract_version': info.contractVersion,
          'country_code': info.countryCode,
          'record_counts': {
            'regions': info.recordCounts.regions,
            'districts': info.recordCounts.districts,
            'wards': info.recordCounts.wards,
          },
        },
      },
    final List<Location> records => {
        'records': [for (final r in records) record(r)],
      },
    final Location r => {'record': record(r)},
    _ => throw StateError('unexpected result of $op'),
  };
}

void main(List<String> arguments) {
  final out = File(arguments[1]).openSync(mode: FileMode.write);
  final buffer = StringBuffer();
  var pending = 0;
  for (final line in File(arguments[0]).readAsLinesSync()) {
    if (line.isEmpty) continue;
    final request = jsonDecode(line) as Map<String, Object?>;
    buffer.writeln(jsonEncode(answer(request['op']! as String,
        (request['args']! as Map).cast<String, Object?>())));
    if (++pending == 2000) {
      out.writeStringSync(buffer.toString());
      buffer.clear();
      pending = 0;
    }
  }
  out.writeStringSync(buffer.toString());
  out.closeSync();
}
