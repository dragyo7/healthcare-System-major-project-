// Git may rewrite a migration's line endings at checkout; that is not a change to the migration.
const assert = require("assert");
const { computeChecksum, matchesChecksum } = require("../../scripts/run_migrations.js");

const lf = "ALTER TABLE a\n  ADD b INT;\n";
const crlf = lf.replace(/\n/g, "\r\n");
for (const applied of [lf, crlf]) {
    for (const onDisk of [lf, crlf]) assert.ok(matchesChecksum(computeChecksum(applied), onDisk));
    assert.ok(!matchesChecksum(computeChecksum(applied), lf.replace("INT", "TEXT")));
    assert.ok(!matchesChecksum(computeChecksum(applied), lf + "\n"));
}
console.log("PASS line endings do not count as a change, any other edit does");
