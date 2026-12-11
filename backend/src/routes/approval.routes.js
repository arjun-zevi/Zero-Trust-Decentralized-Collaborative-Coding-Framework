const express = require("express");
const { authMiddleware } = require("../middleware/auth");
const { requireRole } = require("../middleware/roles");
const {
  approveController,
  getSubmissionHistoryController
} = require("../controllers/approval.controller");

const router = express.Router();

router.post("/approve", authMiddleware, requireRole("owner"), approveController);
router.get(
  "/submission-history",
  authMiddleware,
  requireRole("owner"),
  getSubmissionHistoryController
);

module.exports = router;