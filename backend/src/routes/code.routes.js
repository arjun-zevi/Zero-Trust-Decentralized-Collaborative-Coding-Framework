const express = require("express");
const { authMiddleware } = require("../middleware/auth");
const { upload } = require("../middleware/upload");
const {
  uploadCodeController,
  getAbstractedCodeController,
  recordBlockchainTransactionController,
  submitCodeController,
  getAnomalyResultController,
  getLatestSubmissionController
} = require("../controllers/code.controller");

const router = express.Router();

router.post("/upload-code", authMiddleware, upload.single("sourceCodeFile"), uploadCodeController);
router.get("/abstracted-code", authMiddleware, getAbstractedCodeController);
router.patch("/code-files/:codeFileId/blockchain", authMiddleware, recordBlockchainTransactionController);
router.post("/submit-code", authMiddleware, submitCodeController);
router.get("/anomaly-result", authMiddleware, getAnomalyResultController);
router.get("/latest-submission", authMiddleware, getLatestSubmissionController);

module.exports = router;
