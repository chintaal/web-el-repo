#!/bin/bash

# Quick setup script for Textbook Tools

set -e

# Run from the repository root regardless of where this script is invoked from
# (it lives in scripts/ but references envs/, backend/, frontend/ relative to root).
cd "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "📦 Textbook Tools - Quick Setup"
echo "=============================="

# Check prerequisites
echo "Checking prerequisites..."

if ! command -v docker &> /dev/null; then
    echo "❌ Docker not found. Please install Docker first."
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose not found. Please install Docker Compose first."
    exit 1
fi

echo "✅ Prerequisites OK"

# Create .env files if they don't exist
echo ""
echo "Setting up environment files..."

if [ ! -f .env ]; then
    cp envs/local.env .env
    echo "✅ Created .env from envs/local.env"
else
    echo "✓ .env already exists"
fi

if [ ! -f backend/.env ]; then
    cp backend/.env.example backend/.env
    echo "✅ Created backend/.env"
else
    echo "✓ backend/.env already exists"
fi

if [ ! -f frontend/.env ]; then
    cp frontend/.env.example frontend/.env
    echo "✅ Created frontend/.env"
else
    echo "✓ frontend/.env already exists"
fi

# Start services
echo ""
echo "Starting Docker services..."
docker-compose up -d

echo ""
echo "Waiting for PostgreSQL to be ready..."
sleep 10

# Run migrations
echo ""
echo "Running database migrations..."
docker-compose exec -T backend alembic upgrade head

echo ""
echo "=============================="
echo "✅ Setup complete!"
echo ""
echo "Your application is ready at:"
echo "  Frontend: http://localhost:5173"
echo "  Backend:  http://localhost:8039"
echo "  API Docs: http://localhost:8039/docs"
echo ""
echo "To view logs:"
echo "  docker-compose logs -f"
echo ""
echo "To stop:"
echo "  docker-compose down"
echo ""
echo "Happy deck building! 🎴"
