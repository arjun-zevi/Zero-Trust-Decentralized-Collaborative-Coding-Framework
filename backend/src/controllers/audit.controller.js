const { recordCodeVersion } = require("../services/blockchain.service");

async function recordAuditVersion(req, res, next) {
  try {
    const { projectId, codeHash } = req.body;
    if (!projectId || !codeHash) {
      return res.status(400).json({ message: "projectId and codeHash are required" });
    }

    const result = await recordCodeVersion({ projectId, codeHash });
    return res.json(result);
  } catch (error) {
    return next(error);
  }
}

module.exports = { recordAuditVersion };