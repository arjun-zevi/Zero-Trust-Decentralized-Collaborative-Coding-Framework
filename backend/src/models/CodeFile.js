const mongoose = require("mongoose");

const codeFileSchema = new mongoose.Schema(
  {
    projectId: { type: mongoose.Schema.Types.ObjectId, ref: "Project", required: true },
    uploaderId: { type: mongoose.Schema.Types.ObjectId, ref: "User", required: true },
    filename: { type: String, required: true },
    language: { type: String, default: "javascript" },
    sourceCode: { type: String, required: true },
    // Local integrity anchor; blockchain transaction metadata is optional.
    codeHash: { type: String, default: "" },
    blockchainTxHash: { type: String, default: "" },
    abstractedCode: { type: String, default: "" },
    abstractionMapping: { type: mongoose.Schema.Types.Mixed, default: {} },
    anomalyResult: {
      label: { type: String, default: "normal" },
      anomalyScore: { type: Number, default: 0 },
      isSuspicious: { type: Boolean, default: false },
      features: { type: mongoose.Schema.Types.Mixed, default: {} },
      reasons: [{ type: String }]
    },
    status: {
      type: String,
      enum: ["uploaded", "submitted", "approved", "rejected"],
      default: "uploaded"
    },
    submittedAt: { type: Date }
  },
  { timestamps: true }
);

module.exports = mongoose.model("CodeFile", codeFileSchema);
