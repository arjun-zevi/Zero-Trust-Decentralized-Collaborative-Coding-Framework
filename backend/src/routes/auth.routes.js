const express = require("express");
const { register, login, listCollaborators } = require("../controllers/auth.controller");
const { authMiddleware } = require("../middleware/auth");

const router = express.Router();

router.post("/register", register);
router.post("/login", login);
router.get("/collaborators", authMiddleware, listCollaborators);

module.exports = router;
