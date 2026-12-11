const express = require("express");
const cors = require("cors");
const helmet = require("helmet");
const dotenv = require("dotenv");
const path = require("path");
const { connectDB } = require("./config/db");
const { errorHandler } = require("./middleware/errorHandler");

dotenv.config({ path: path.resolve(__dirname, "../../.env") });

const app = express();
app.use(helmet());
app.use(cors());
app.use(express.json({ limit: "2mb" }));

app.use("/api/auth", require("./routes/auth.routes"));
app.use("/api", require("./routes/project.routes"));
app.use("/api", require("./routes/code.routes"));
app.use("/api", require("./routes/approval.routes"));
app.use("/api", require("./routes/audit.routes"));
app.use(errorHandler);

const PORT = process.env.PORT || 5000;
connectDB(process.env.MONGO_URI)
  .then(() => {
    app.listen(PORT, "0.0.0.0", () => console.log(`Backend running on ${PORT}`));
  })
  .catch((err) => {
    console.error("DB connection error", err.message);
    process.exit(1);
  });