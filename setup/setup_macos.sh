#!/bin/bash

# macOS Setup Script for elite_singles Browser Automation

echo "=== elite_singles Browser Automation Setup (macOS) ==="

# Check if Python is installed
echo "Checking Python installation..."
if ! command -v python3 &> /dev/null; then
    echo "Python 3 is not installed. Installing via Homebrew..."
    if ! command -v brew &> /dev/null; then
        echo "Homebrew is not installed. Please install from https://brew.sh/"
        exit 1
    fi
    brew install python3
fi
echo "Found: $(python3 --version)"

# Check if Docker is installed
echo "Checking Docker installation..."
if ! command -v docker &> /dev/null; then
    echo "Docker is not installed. Please install Docker Desktop from https://www.docker.com/products/docker-desktop"
    exit 1
fi
echo "Found: $(docker --version)"

# Create virtual environment
echo "Creating virtual environment..."
if [ -d "venv" ]; then
    echo "Virtual environment already exists, skipping..."
else
    python3 -m venv venv
    echo "Virtual environment created"
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo "Upgrading pip..."
pip install --upgrade pip

# Install requirements
echo "Installing Python dependencies..."
pip install -r requirements.txt

# Install Playwright browsers
echo "Installing Playwright browsers..."
playwright install chromium

# Start NST Browser with Docker
echo "Starting NST Browser with Docker..."
docker-compose up -d nst-browser

# Wait for NST Browser to be ready
echo "Waiting for NST Browser to be ready..."
sleep 10

# Check NST Browser connection
echo "Checking NST Browser connection..."
if curl -s http://localhost:3000 > /dev/null; then
    echo "NST Browser is running!"
else
    echo "Warning: Could not connect to NST Browser. Make sure Docker is running."
fi

# Create .env file if it doesn't exist
if [ ! -f ".env" ]; then
    echo "Creating .env file from .env.example..."
    cp .env.example .env
    echo "Please edit .env file with your configuration"
fi

echo ""
echo "=== Setup Complete ==="
echo "To run the quick demo:"
echo "  source venv/bin/activate"
echo "  python quick_demo/hello_world_demo.py"
echo ""
echo "To run the main application:"
echo "  python src/main.py"

