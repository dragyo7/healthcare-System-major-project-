// Knowledge Management permissions (DEC-089). Separate from clinical and patient permissions: a staff account
// reaches /api/knowledge only with an explicit, unrevoked grant, checked against the database on every request.
const crypto = require("crypto");
const jwt = require("jsonwebtoken");
const db = require("../config/db");
const { audit } = require("../services/knowledgeService");

const STAFF_ROLES = ["doctor", "pharmacist", "receptionist"];

const authenticateKnowledgeUser = async (req, res, next) => {
    try {
        const header = req.headers.authorization || "";
        if (!header.startsWith("Bearer ")) {
            return res.status(401).json({ message: "Authentication token required" });
        }
        let decoded;
        try {
            decoded = jwt.verify(header.slice(7), process.env.JWT_SECRET);
        } catch (_) {
            return res.status(401).json({ message: "Invalid or expired token" });
        }
        const [users] = await db.execute(
            "SELECT user_id, full_name, role, staff_status, account_status FROM users WHERE user_id = ?", [decoded.user_id]);
        const user = users[0];
        if (!user || user.role !== decoded.role || !STAFF_ROLES.includes(user.role)
            || user.staff_status !== "approved" || user.account_status === "disabled") {
            return res.status(403).json({ message: "Knowledge management is for approved staff accounts only", error: "KNOWLEDGE_STAFF_ONLY" });
        }
        const [grants] = await db.execute(
            "SELECT permission, review_scope FROM knowledge_permission_grants WHERE user_id = ? AND revoked_at IS NULL", [user.user_id]);
        req.knowledgeUser = {
            user_id: user.user_id,
            role: user.role,
            label: `${user.role}:${user.user_id} ${user.full_name}`,
            permissions: [...new Set(grants.map((g) => g.permission))],
            reviewScopes: [...new Set(grants.filter((g) => g.permission === "knowledge.review" && g.review_scope).map((g) => g.review_scope))]
        };
        next();
    } catch (error) {
        console.error("Knowledge auth error:", error);
        res.status(500).json({ message: "Server error" });
    }
};

// Any one of the listed permissions. Refusals are audited too.
const requireKnowledgePermission = (...permissions) => async (req, res, next) => {
    if (permissions.some((p) => req.knowledgeUser.permissions.includes(p))) return next();
    await audit(req.knowledgeUser, `${req.method} ${req.baseUrl}${req.route ? req.route.path : ""}`, "refused",
        { details: { reason: `requires ${permissions.join(" or ")}` } }).catch(() => {});
    return res.status(403).json({ message: `This action requires the ${permissions.join(" or ")} permission`, error: "KNOWLEDGE_PERMISSION_REQUIRED" });
};

// Granting permissions is an operator action, as staff approval is: the OPERATOR_SECRET header, compared in constant time.
const requireOperator = (req, res, next) => {
    const configured = (process.env.OPERATOR_SECRET || "").trim();
    const given = String(req.headers["x-operator-secret"] || "");
    const ok = configured.length > 0 && given.length === configured.length
        && crypto.timingSafeEqual(Buffer.from(given), Buffer.from(configured));
    if (!ok) {
        return res.status(403).json({ message: "Granting knowledge permissions requires the operator secret", error: "OPERATOR_REQUIRED" });
    }
    req.knowledgeUser = { user_id: null, label: "operator", permissions: [], reviewScopes: [] };
    next();
};

module.exports = { authenticateKnowledgeUser, requireKnowledgePermission, requireOperator };
