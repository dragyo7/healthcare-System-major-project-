/**
 * scratch/start_test_backend.js
 * Launches the Express backend on isolated port 5001 against rag_healthcare_test
 */
process.env.PORT = "5001";
process.env.DB_NAME = "rag_healthcare_test";
process.env.DB_HOST = "localhost";
process.env.DB_USER = "root";
process.env.DB_PASSWORD = "bhumi";
process.env.JWT_SECRET = "rag_healthcare_secret";
process.env.ALLOW_DESTRUCTIVE_DATABASE_TESTS = "true";

require("../Portal Major P/Bhumi/Doctor portal/backend/server.js");
