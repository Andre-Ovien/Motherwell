import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import { Pool, type PoolClient } from "pg";

const migrations = [
  { version: 2, filename: "002_e2ee_relay.sql" },
  { version: 3, filename: "003_e2ee_assigned_index.sql" },
];

let pool: Pool | undefined;
let db: PoolClient | undefined;
try {
  const production = process.env.NODE_ENV === "production";
  const connectionString =
    process.env.MESSAGING_MIGRATION_DATABASE_URL ??
    (production ? undefined : process.env.MESSAGING_DATABASE_URL);
  if (!connectionString) throw new Error("Migration database is required");
  const url = new URL(connectionString);
  if (
    !["postgres:", "postgresql:"].includes(url.protocol) ||
    !url.hostname ||
    (production &&
      url.searchParams.getAll("sslmode").join(",") !== "verify-full")
  )
    throw new Error("Invalid migration database URL");
  pool = new Pool({ connectionString, max: 1, connectionTimeoutMillis: 5000 });
  db = await pool.connect();
  const directory = import.meta.url.endsWith(".ts")
    ? "../migrations/"
    : "../../migrations/";
  await db.query("BEGIN");
  await db.query(
    "SELECT pg_advisory_xact_lock(hashtext('motherwell-e2ee-migration'))",
  );
  await db.query("CREATE SCHEMA IF NOT EXISTS messaging_e2ee");
  await db.query(`
    CREATE TABLE IF NOT EXISTS messaging_e2ee.schema_migrations (
      version integer PRIMARY KEY, digest text NOT NULL
    )
  `);
  for (const { version, filename } of migrations) {
    const sql = await readFile(
      new URL(directory + filename, import.meta.url),
      "utf8",
    );
    const digest = createHash("sha256").update(sql).digest("hex");
    const applied = await db.query<{ digest: string }>(
      "SELECT digest FROM messaging_e2ee.schema_migrations WHERE version = $1",
      [version],
    );
    if (applied.rows[0]) {
      if (applied.rows[0].digest !== digest)
        throw new Error("Applied encrypted relay migration was changed");
    } else {
      await db.query(sql);
      await db.query(
        "INSERT INTO messaging_e2ee.schema_migrations (version, digest) VALUES ($1, $2)",
        [version, digest],
      );
    }
  }
  await db.query("COMMIT");
  process.stdout.write("Encrypted relay schema is ready.\n");
} catch {
  await db?.query("ROLLBACK").catch(() => undefined);
  process.stderr.write("Encrypted relay migration failed.\n");
  process.exitCode = 1;
} finally {
  db?.release();
  await pool?.end();
}
