import { writeFile } from "node:fs/promises";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import openapiTS, { astToString } from "openapi-typescript";

const source = process.env.OPENAPI_URL || "http://localhost:8000/openapi.json";
const url = /^https?:/.test(source) ? new URL(source) : pathToFileURL(resolve(source));
const schema = await openapiTS(url);
await writeFile(new URL("./src/api/schema.d.ts", import.meta.url), astToString(schema));
