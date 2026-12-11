const mongoose = require("mongoose");

const invitationSchema = new mongoose.Schema(
  {
    projectId: { type: mongoose.Schema.Types.ObjectId, ref: "Project", required: true },
    inviterId: { type: mongoose.Schema.Types.ObjectId, ref: "User", required: true },
    inviteeId: { type: mongoose.Schema.Types.ObjectId, ref: "User", required: true },
    status: { type: String, enum: ["pending", "accepted", "rejected"], default: "pending" },
    respondedAt: { type: Date }
  },
  { timestamps: true }
);

invitationSchema.index({ projectId: 1, inviteeId: 1, status: 1 });

module.exports = mongoose.model("Invitation", invitationSchema);
