const express = require("express");
const { authMiddleware } = require("../middleware/auth");
const { requireRole } = require("../middleware/roles");
const {
  createProjectController,
  listProjectsController,
  addCollaboratorController,
  listInvitationsController,
  respondToInvitationController
} = require("../controllers/project.controller");

const router = express.Router();

router.get("/projects", authMiddleware, listProjectsController);
router.get("/invitations", authMiddleware, requireRole("collaborator"), listInvitationsController);
router.patch("/invitations/:invitationId", authMiddleware, requireRole("collaborator"), respondToInvitationController);
router.post("/projects", authMiddleware, requireRole("owner"), createProjectController);
router.post(
  "/projects/:projectId/collaborators",
  authMiddleware,
  requireRole("owner"),
  addCollaboratorController
);

module.exports = router;
