# Sepolia audit layer

This contract stores only a project ID, the SHA-256 hash of an uploaded code
version, the MetaMask address that anchored it, and a timestamp. It does not
replace MongoDB or the AI service.

1. Open `CodeAuditRegistry.sol` in Remix.
2. Compile with Solidity `0.8.20`.
3. In MetaMask, select **Sepolia** and deploy through Remix's **Injected Provider**.
4. Copy the deployed address into `frontend/.env`:

```env
VITE_AUDIT_CONTRACT_ADDRESS=0xYourDeployedContractAddress
```

5. Restart Vite with `npm run dev`.

If the address is blank, the existing upload and collaborator workflow runs
exactly as before and no wallet prompt appears. If MetaMask is rejected or on
the wrong network, the upload still succeeds and only the blockchain anchor is
skipped.
