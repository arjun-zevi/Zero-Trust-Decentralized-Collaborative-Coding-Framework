const express = require("express");
const { authMiddleware } = require("../middleware/auth");
const { requireRole } = require("../middleware/roles");
const { recordAuditVersion } = require("../controllers/audit.controller");

const router = express.Router();

router.post(
	"/audit/record",
	authMiddleware,
	requireRole("owner", "collaborator"),
	recordAuditVersion
);

module.exports = router;