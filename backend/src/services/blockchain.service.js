const { ethers } = require("ethers");

const ABI = [
  "function recordVersion(string projectId, bytes32 codeHash) returns (uint256 versionId)"
];

function getAuditContract() {
  const { SEPOLIA_RPC_URL, AUDIT_PRIVATE_KEY, AUDIT_CONTRACT_ADDRESS } = process.env;
  if (!SEPOLIA_RPC_URL || !AUDIT_PRIVATE_KEY || !AUDIT_CONTRACT_ADDRESS) {
    const error = new Error("Blockchain audit is not configured on the server");
    error.statusCode = 503;
    throw error;
  }

  const provider = new ethers.JsonRpcProvider(SEPOLIA_RPC_URL);
  const signer = new ethers.Wallet(AUDIT_PRIVATE_KEY, provider);
  return new ethers.Contract(AUDIT_CONTRACT_ADDRESS, ABI, signer);
}

async function recordCodeVersion({ projectId, codeHash }) {
  if (!/^0x[0-9a-fA-F]{64}$/.test(codeHash)) {
    const error = new Error("codeHash must be a 32-byte hexadecimal value");
    error.statusCode = 400;
    throw error;
  }

  const contract = getAuditContract();
  const transaction = await contract.recordVersion(projectId, codeHash);
  // Once a transaction hash exists the RPC node has accepted the broadcast.
  // Waiting for a Sepolia block here can time out and unnecessarily prevent
  // the code submission from completing; confirmation can be checked later
  // on the block explorer using this hash.
  return { transactionHash: transaction.hash };
}

module.exports = { recordCodeVersion };
