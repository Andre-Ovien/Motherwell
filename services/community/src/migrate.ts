import { readFile } from "node:fs/promises";
import { createHash } from "node:crypto";
import { Pool, type PoolClient } from "pg";

const migrations = ["001_community.sql", "002_post_images.sql", "003_post_bookmarks.sql"];
let pool: Pool | undefined, db: PoolClient | undefined;
try {
  const url = process.env.COMMUNITY_MIGRATION_DATABASE_URL;
  const owner = process.env.COMMUNITY_MIGRATION_OWNER;
  const appRole = process.env.COMMUNITY_MIGRATION_APP_ROLE;
  const identifier = /^[a-z][a-z0-9_]{0,62}$/;
  if (!url || !owner || !appRole || !identifier.test(owner) || !identifier.test(appRole))
    throw new Error();
  const database = new URL(url);
  if (
    !["postgres:", "postgresql:"].includes(database.protocol) ||
    !database.hostname ||
    (process.env.NODE_ENV === "production" &&
      database.searchParams.getAll("sslmode").join(",") !== "verify-full")
  )
    throw new Error();
  pool = new Pool({ connectionString: url, max: 1, connectionTimeoutMillis: 5000 });
  db = await pool.connect();
  await db.query("BEGIN");
  await db.query(
    "SELECT pg_advisory_xact_lock(hashtext('motherwell-community-migration'))",
  );
  const role = (
    await db.query("SELECT rolcanlogin FROM pg_roles WHERE rolname=$1", [owner])
  ).rows[0];
  if (!role || role.rolcanlogin !== false) throw new Error();
  const runtimeRole = (await db.query(
    `SELECT rolcanlogin AND NOT (rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls)
      AND NOT pg_has_role(rolname,$2,'MEMBER') AS restricted FROM pg_roles WHERE rolname=$1`,
    [appRole, owner],
  )).rows[0];
  if (runtimeRole?.restricted !== true) throw new Error();
  await db.query(`SET LOCAL ROLE "${owner}"`);
  let initialized = Boolean((await db.query(
    "SELECT to_regclass('community_content.schema_migrations') AS name",
  )).rows[0]?.name);
  const directory = import.meta.url.endsWith(".ts") ? "../migrations/" : "../../migrations/";
  for (const path of migrations) {
    const version = path.slice(0, 3);
    const sql = await readFile(new URL(directory + path, import.meta.url), "utf8");
    const digest = createHash("sha256").update(sql).digest("hex");
    const prior = (
      initialized ? (await db.query(
        "SELECT digest FROM community_content.schema_migrations WHERE version=$1", [version],
      )).rows[0] : undefined
    );
    if (prior) {
      if (prior.digest !== digest) throw new Error();
      continue;
    }
    // Do not silently run the original schema migration over unverified data.
    if (initialized && version === "001") throw new Error();
    await db.query(sql);
    if (!initialized) {
      await db.query(
        "CREATE TABLE community_content.schema_migrations(version text PRIMARY KEY,digest text NOT NULL,applied_at timestamptz NOT NULL DEFAULT now())",
      );
      initialized = true;
    }
    await db.query(
      "INSERT INTO community_content.schema_migrations(version,digest) VALUES($1,$2)",
      [version, digest],
    );
  }
  await db.query(`
    GRANT USAGE ON SCHEMA community_content TO "${appRole}";
    GRANT SELECT, INSERT ON community_content.posts, community_content.comments,
      community_content.likes, community_content.reports, community_content.events,
      community_content.receipts, community_content.outbox TO "${appRole}";
    GRANT UPDATE(status, version, updated_at)
      ON community_content.posts, community_content.comments TO "${appRole}";
    GRANT UPDATE(is_active, version, updated_at) ON community_content.likes TO "${appRole}";
    GRANT UPDATE(status, version, resolved_at, updated_at)
      ON community_content.reports TO "${appRole}";
    GRANT UPDATE(published_at) ON community_content.outbox TO "${appRole}";
    GRANT USAGE, SELECT ON SEQUENCE community_content.outbox_id_seq TO "${appRole}";
    GRANT SELECT, DELETE ON community_content.post_images, community_content.post_bookmarks
      TO "${appRole}";
    GRANT INSERT(id, owner_id, upload_key_digest, payload_digest, image_ciphertext),
      UPDATE(post_id) ON community_content.post_images TO "${appRole}";
    GRANT INSERT(member_id, post_id) ON community_content.post_bookmarks TO "${appRole}";
  `);
  await db.query("COMMIT");
  process.stdout.write("Reviewed Community content migration is current.\n");
} catch {
  await db?.query("ROLLBACK").catch(() => undefined);
  process.stderr.write(
    "Community migration failed. Check the privileged connection, NOLOGIN owner, restricted application role, and reviewed migration files.\n",
  );
  process.exitCode = 1;
} finally {
  db?.release();
  await pool?.end();
}
