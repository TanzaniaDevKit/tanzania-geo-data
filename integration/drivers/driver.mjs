// Integration driver for the JavaScript SDK. See integration/README.md.
//
//     node driver.mjs <requests.jsonl> <answers.jsonl> <file URL of the built SDK entry point>
//
// Reads one request per line, calls the SDK, writes one normalised answer per line.

import fs from "node:fs";

const [requests, answers, entry] = process.argv.slice(2);
const geo = await import(entry);

const camel = (name) => name.replace(/_([a-z])/g, (_, c) => c.toUpperCase());
const record = (r) => [
  r.id,
  r.name,
  r.level,
  r.countryCode,
  r.parentId,
  r.districtId ?? null,
  r.regionId ?? null,
];

function answer({ op, args }) {
  const { within, limit, fuzzy, ...rest } = args;
  const options = {};
  if (within !== undefined) options.within = within;
  if (limit !== undefined) options.limit = limit;
  if (fuzzy !== undefined) options.fuzzy = fuzzy;
  let result;
  try {
    result = geo[camel(op)](...Object.values(rest), options);
  } catch (error) {
    if (error instanceof geo.AmbiguousNameError) {
      return { error: "ambiguous_name", records: error.matches.map(record) };
    }
    if (error instanceof RangeError || error instanceof TypeError) {
      return { error: "invalid_argument" };
    }
    throw error;
  }
  if (op === "get_dataset_info") {
    return {
      info: {
        dataset_version: result.datasetVersion,
        schema_version: result.schemaVersion,
        contract_version: result.contractVersion,
        country_code: result.countryCode,
        record_counts: {
          regions: result.recordCounts.regions,
          districts: result.recordCounts.districts,
          wards: result.recordCounts.wards,
        },
      },
    };
  }
  if (result === null) return { none: true };
  if (typeof result === "string") return { value: result };
  if (Array.isArray(result)) return { records: result.map(record) };
  return { record: record(result) };
}

const out = fs.openSync(answers, "w");
let buffer = [];
for (const line of fs.readFileSync(requests, "utf8").split("\n")) {
  if (line === "") continue;
  buffer.push(JSON.stringify(answer(JSON.parse(line))));
  if (buffer.length === 2000) {
    fs.writeSync(out, `${buffer.join("\n")}\n`);
    buffer = [];
  }
}
if (buffer.length > 0) fs.writeSync(out, `${buffer.join("\n")}\n`);
fs.closeSync(out);
