import { readFile } from "node:fs/promises";
import { Pool } from "pg";
import { config } from "./config.js";
const cfg = config();
const pool = new Pool({ connectionString: cfg.databaseUrl, max: 1 });
try {
  const sql = await readFile(
    new URL("../migrations/001_initial.sql", import.meta.url),
    "utf8",
  );
  await pool.query("BEGIN");
  await pool.query(
    "SELECT pg_advisory_xact_lock(hashtext('motherwell-messaging-migration'))",
  );
  await pool.query(sql);
  await pool.query("COMMIT");
  process.stdout.write("Messaging schema is ready.\n");
} catch {
  await pool.query("ROLLBACK").catch(() => undefined);
  process.stderr.write(
    "Messaging migration failed. Check private database configuration.\n",
  );
  process.exitCode = 1;
} finally {
  await pool.end();
}
