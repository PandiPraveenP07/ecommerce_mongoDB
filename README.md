# STYLEHUB — MongoDB + FastAPI + React E-Commerce Platform

STYLEHUB is a full-stack e-commerce platform powered by **MongoDB (`stylehub_db`)**, **PyMongo Async (`AsyncMongoClient`)**, **FastAPI**, and **React (Vite)**.

## Architecture

```text
backend/
  app/
    config/         # Environment settings & reusable AsyncMongoClient manager
    models/         # BSON ObjectId types, $jsonSchema validators & index definitions
    schemas/        # Pydantic v2 request/response validation schemas
    repositories/   # Async MongoDB CRUD, atomic stock updates, aggregations, geo queries
    services/       # Business logic, transactional checkout, analytics, personalization
    routes/         # FastAPI REST & WebSocket routers
    middleware/     # JWT auth, role guards, centralized error & request logging
    utils/          # Security, cursor pagination, transactions, change streams, seed
    main.py         # Lifespan, CORS, routers
  tests/            # Pytest async end-to-end test suite
frontend/           # React + Vite SPA connected to all FastAPI modules
```

## MongoDB Collections (`stylehub_db`)

1. `users`
2. `sellers`
3. `delivery_agents` (`2dsphere` geospatial index on `current_location`)
4. `products` (`$text` index + compound filter indexes + keyset cursor indexes)
5. `categories`
6. `brands`
7. `carts`
8. `wishlists`
9. `orders`
10. `payments`
11. `addresses` (`2dsphere` index on `location`)
12. `reviews`
13. `coupons`
14. `inventory` (atomic conditional stock updates)
15. `shipments` (`2dsphere` index on `current_location`)
16. `notifications` (optional TTL index + Change Streams real-time push)
17. `returns`
18. `recommendations` (TTL index on `expires_at`)
19. `search_history`
20. `recently_viewed` (TTL index 90 days)
21. `loyalty_transactions`
22. `otp_records` (TTL index on `expires_at`)

## Quick Start

### 1. Backend
```bash
cd backend
cp .env.example .env
# Edit .env with your MongoDB Atlas connection string:
# MONGODB_URL=mongodb+srv://YOUR_USERNAME:YOUR_PASSWORD@YOUR_CLUSTER.mongodb.net/
# DATABASE_NAME=stylehub_db
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```

### 3. Demo Accounts (Auto-Seeded in Development)
- **Customer:** `shopper@stylehub.com` / `Shopper@123`
- **Seller:** `seller@stylehub.com` / `Seller@123`
- **Delivery Agent:** `agent@stylehub.com` / `Agent@123`
- **Admin:** `admin@stylehub.com` / `Admin@123`
