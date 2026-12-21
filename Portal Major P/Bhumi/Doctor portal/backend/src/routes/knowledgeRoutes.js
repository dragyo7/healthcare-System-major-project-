// /api/knowledge (DEC-089). Every route checks the database for an explicit knowledge permission; grants need the
// operator secret. These routes never read patient tables.
const express = require("express");
const k = require("../controllers/knowledgeController");
const { authenticateKnowledgeUser, requireKnowledgePermission: need, requireOperator } = require("../middleware/knowledgeAuth");

const router = express.Router();
const wrap = (fn) => (req, res, next) => Promise.resolve(fn(req, res, next)).catch((err) => {
    console.error("Knowledge route error:", err);
    if (!res.headersSent) res.status(500).json({ message: "Server error" });
});
const any = need(...k.PERMISSIONS);

router.get("/grants", requireOperator, wrap(k.listGrants));
router.post("/grants", requireOperator, wrap(k.addGrant));
router.post("/grants/:grantId/revoke", requireOperator, wrap(k.revokeGrant));

router.use(wrap(authenticateKnowledgeUser));
router.get("/me", wrap(k.me));
router.get("/stats", any, wrap(k.stats));
router.get("/proposals", any, wrap(k.listProposals));
router.get("/proposals/:id", any, wrap(k.getOne));
router.post("/proposals", need("knowledge.contribute"), wrap(k.create));
router.post("/proposals/:id/redraft", need("knowledge.contribute"), wrap(k.redraft));
router.post("/proposals/:id/submit", need("knowledge.contribute"), wrap(k.submit));
router.post("/proposals/:id/withdraw", need("knowledge.contribute"), wrap(k.withdraw));
router.post("/proposals/:id/preview", need("knowledge.contribute", "knowledge.review"), wrap(k.preview));
router.post("/proposals/:id/approve", need("knowledge.review"), wrap(k.approve));
router.post("/proposals/:id/reject", need("knowledge.review"), wrap(k.reject));
router.post("/publish", need("knowledge.publish"), wrap(k.publish));
router.get("/versions", any, wrap(k.listVersions));
router.post("/versions/:version/rollback", need("knowledge.rollback"), wrap(k.rollback));
router.get("/audit", any, wrap(k.listAudit));
router.get("/trusted-publishers", any, wrap(k.listPublishers));
router.post("/trusted-publishers", need("knowledge.manage_sources"), wrap(k.addPublisher));
router.delete("/trusted-publishers/:domain", need("knowledge.manage_sources"), wrap(k.removePublisher));

module.exports = router;
