# Hardhat Sepolia deployment

From this directory:

```powershell
npm install
Copy-Item .env.example .env
```

Edit `blockchain/.env` with a Sepolia RPC URL and a dedicated test-wallet private key. Keep this file private and never commit it.

Compile and deploy:

```powershell
npm run compile
npm run deploy:sepolia
```

The deploy script prints the contract address. Put that address in `frontend/.env`:

```env
VITE_AUDIT_CONTRACT_ADDRESS=0xDeployedContractAddress
```

Restart the frontend after changing `.env`. If this variable is blank, the existing application workflow runs without blockchain prompts.
