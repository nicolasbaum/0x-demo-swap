#!/bin/bash

set -e

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "ERROR: Virtual environment not found"
    echo "Please run ./setup.sh first"
    exit 1
fi

# Check if .env exists
if [ ! -f ".env" ]; then
    echo "ERROR: .env file not found"
    echo "Please copy env.template to .env and fill in your credentials"
    echo "Run: cp env.template .env"
    exit 1
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate


