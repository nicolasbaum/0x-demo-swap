#!/bin/bash

# 0x Swap API Demo Setup Script

set -e

echo "0x Swap API Demo - Setup"
echo "======================="
echo ""

# Check Python version
echo "Checking Python version..."
if ! command -v python3 &> /dev/null; then
    echo "ERROR: python3 not found. Please install Python 3.8 or higher."
    exit 1
fi

python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "Found Python $python_version"

# Create virtual environment
if [ -d "venv" ]; then
    echo ""
    echo "Virtual environment already exists"
else
    echo ""
    echo "Creating virtual environment..."
    python3 -m venv venv
    echo "Virtual environment created"
fi

# Activate virtual environment
echo ""
echo "Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo ""
echo "Upgrading pip..."
pip install --upgrade pip > /dev/null 2>&1

# Install dependencies
echo ""
echo "Installing dependencies..."
pip install -r requirements.txt

# Check if .env exists
if [ -f ".env" ]; then
    echo ""
    echo ".env file already exists"
else
    echo ""
    echo "Creating .env file from template..."
    cp env.template .env
    echo "Created .env file"
    echo ""
    echo "IMPORTANT: Edit the .env file with your actual values:"
    echo "  1. ZEROX_API_KEY - Get from https://dashboard.0x.org/apps"
    echo "  2. WALLET_PRIVATE_KEY - Your wallet's private key (keep secret!)"
    echo "  3. TAKER_ADDRESS - Your wallet address"
    echo ""
    echo "Run: nano .env (or use your preferred editor)"
fi
