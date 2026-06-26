#!/bin/bash

# Textbook Tools - Local Setup (No Docker)
# This script sets up the application to run locally without Docker

set -e

# Run from the repository root regardless of where this script is invoked from
# (it lives in scripts/ but references backend/, frontend/, etc. relative to root).
cd "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "📦 Textbook Tools - Local Setup"
echo "=============================="

# Check prerequisites
echo ""
echo "Checking prerequisites..."

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 not found. Please install Python 3.11 or higher."
    exit 1
fi

PYTHON_VERSION=$(python3 --version | cut -d' ' -f2)
echo "✓ Python $PYTHON_VERSION"

# Check Poetry
if ! command -v poetry &> /dev/null; then
    echo "❌ Poetry not found. Installing..."
    curl -sSL https://install.python-poetry.org | python3 -
    export PATH="$HOME/.local/bin:$PATH"
fi
echo "✓ Poetry $(poetry --version | cut -d' ' -f3)"

# Check Node.js
if ! command -v node &> /dev/null; then
    echo "❌ Node.js not found. Please install Node.js 20 or higher."
    exit 1
fi
echo "✓ Node.js $(node --version)"

# Check npm
if ! command -v npm &> /dev/null; then
    echo "❌ npm not found. Please install npm."
    exit 1
fi
echo "✓ npm $(npm --version)"

# Check PostgreSQL
echo ""
echo "Checking PostgreSQL..."
if ! command -v psql &> /dev/null; then
    echo "⚠️  PostgreSQL client not found."
    echo "   Please install PostgreSQL 14+ and ensure it's running."
    echo ""
    echo "   macOS: brew install postgresql@18"
    echo "   Ubuntu: sudo apt install postgresql-18"
    echo ""
    read -p "Do you have PostgreSQL installed and running? (y/n) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        echo "Please install PostgreSQL and run this script again."
        exit 1
    fi
else
    echo "✓ PostgreSQL client found"
fi

# Database setup
echo ""
echo "=============================="
echo "Database Setup"
echo "=============================="
echo ""
echo "We need to create a PostgreSQL database."
echo "Default credentials:"
echo "  Database: textbook_tools_db"
echo "  User: textbook_user"
echo "  Password: textbook_pass"
echo ""
read -p "Use default credentials? (y/n) " -n 1 -r
echo

if [[ $REPLY =~ ^[Yy]$ ]]; then
    DB_NAME="textbook_tools_db"
    DB_USER="textbook_user"
    DB_PASS="textbook_pass"
    DB_HOST="localhost"
    DB_PORT="5432"
else
    read -p "Database name: " DB_NAME
    read -p "Database user: " DB_USER
    read -p "Database password: " -s DB_PASS
    echo
    read -p "Database host [localhost]: " DB_HOST
    DB_HOST=${DB_HOST:-localhost}
    read -p "Database port [5432]: " DB_PORT
    DB_PORT=${DB_PORT:-5432}
fi

DATABASE_URL="postgresql://${DB_USER}:${DB_PASS}@${DB_HOST}:${DB_PORT}/${DB_NAME}"

echo ""
echo "Creating database and user..."
echo ""

# Try to create database
DB_CREATED=false

# Method 1: Try with postgres user
if psql -U postgres -lqt | cut -d \| -f 1 | grep -qw ${DB_NAME} 2>/dev/null; then
    echo "✓ Database already exists"
    DB_CREATED=true
else
    psql -U postgres -c "CREATE USER ${DB_USER} WITH PASSWORD '${DB_PASS}';" 2>/dev/null || true
    psql -U postgres -c "CREATE DATABASE ${DB_NAME} OWNER ${DB_USER};" 2>/dev/null && DB_CREATED=true
    psql -U postgres -c "GRANT ALL PRIVILEGES ON DATABASE ${DB_NAME} TO ${DB_USER};" 2>/dev/null || true
fi

# Method 2: If that failed, provide manual instructions
if [ "$DB_CREATED" = false ]; then
    echo ""
    echo "⚠️  Could not create database automatically."
    echo "Please create it manually by running these commands:"
    echo ""
    echo "  psql -U postgres"
    echo "  CREATE USER ${DB_USER} WITH PASSWORD '${DB_PASS}';"
    echo "  CREATE DATABASE ${DB_NAME} OWNER ${DB_USER};"
    echo "  GRANT ALL PRIVILEGES ON DATABASE ${DB_NAME} TO ${DB_USER};"
    echo "  \\q"
    echo ""
    read -p "Press Enter after you've created the database..."
fi

echo "✓ Database setup complete"

# Backend setup
echo ""
echo "=============================="
echo "Backend Setup"
echo "=============================="

cd backend

# Create .env
echo ""
echo "Creating backend/.env..."
cat > .env <<EOF
DATABASE_URL=${DATABASE_URL}
APP_NAME=Textbook Tools
DEBUG=True
HOST=0.0.0.0
PORT=8039
UPLOAD_DIR=./uploads
MAX_UPLOAD_SIZE=52428800
PDF_DPI=150
PDF_QUALITY=95
DEFAULT_DECK_NAME=Textbook Tools
EOF
echo "✓ Created backend/.env"

# Install dependencies
echo ""
echo "Installing backend dependencies..."
poetry install
echo "✓ Backend dependencies installed"

# Create uploads directory
mkdir -p uploads/books
echo "✓ Created uploads directory"

# Run migrations
echo ""
echo "Running database migrations..."
poetry run alembic upgrade head
echo "✓ Migrations complete"

cd ..

# Frontend setup
echo ""
echo "=============================="
echo "Frontend Setup"
echo "=============================="

cd frontend

# Create .env
echo ""
echo "Creating frontend/.env..."
cat > .env <<EOF
VITE_API_URL=http://localhost:8039
EOF
echo "✓ Created frontend/.env"

# Install dependencies
echo ""
echo "Installing frontend dependencies..."
npm install
echo "✓ Frontend dependencies installed"

cd ..

# Run scripts already live in scripts/ — no need to generate them.
echo ""
echo "=============================="
echo "✅ Setup Complete!"
echo "=============================="
echo ""
echo "To start the application:"
echo ""
echo "Option 1: Use the Makefile (recommended)"
echo "  Terminal 1: make dev-backend"
echo "  Terminal 2: make dev-frontend"
echo ""
echo "Option 2: Run the scripts directly"
echo "  Terminal 1: ./scripts/run-backend.sh"
echo "  Terminal 2: ./scripts/run-frontend.sh"
echo ""
echo "Option 3: Run both in the background"
echo "  ./scripts/run-both.sh"
echo ""
echo "Access the application:"
echo "  Frontend: http://localhost:5173"
echo "  API Docs: http://localhost:8039/docs"
echo ""
echo "Database connection:"
echo "  psql \"${DATABASE_URL}\""
echo ""
echo "=============================="
