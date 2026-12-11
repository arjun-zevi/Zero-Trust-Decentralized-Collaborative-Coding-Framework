function abstractLogic(sourceCode) {
  const lines = sourceCode.split("\n").filter((line) => line.trim().length > 0);
  const firstLines = lines.slice(0, 12).join("\n");
  return firstLines || "No logic found to abstract.";
}

function detectAnomaly(sourceCode) {
  const suspiciousPatterns = ["eval(", "child_process", "exec(", "rm -rf", "process.env"];
  const reasons = suspiciousPatterns.filter((pattern) => sourceCode.includes(pattern));
  const score = Math.min(1, reasons.length * 0.25);

  return {
    score,
    isAnomalous: score >= 0.5,
    reasons: reasons.length ? reasons : ["No anomaly signatures detected"]
  };
}

module.exports = { abstractLogic, detectAnomaly };