#!/bin/bash

# Linux Setup Script for elite_singles Browser Automation

echo "=== elite_singles Browser Automation Setup (Linux) ==="

# Detect package manager
if command -v apt-get &> /dev/null; then
    PKG_MANAGER="apt"
elif command -v yum &> /dev/null; then
    PKG_MANAGER="yum"
elif command -v dnf &> /dev/null; then
    PKG_MANAGER="dnf"
else
    echo "Could not detect package manager. Please install Python 3.8+ and Docker manually."
    exit 1
fi

# Check if Python is installed
echo "Checking Python installation..."
if ! command -v python3 &> /dev/null; then
    echo "Python 3 is not installed. Installing..."
    if [ "$PKG_MANAGER" = "apt" ]; then
        sudo apt-get update
        sudo apt-get install -y python3 python3-pip python3-venv
    elif [ "$PKG_MANAGER" = "yum" ] || [ "$PKG_MANAGER" = "dnf" ]; then
        sudo $PKG_MANAGER install -y python3 python3-pip
    fi
fi
echo "Found: $(python3 --version)"

# Check if Docker is installed
echo "Checking Docker installation..."
if ! command -v docker &> /dev/null; then
    echo "Docker is not installed. Please install Docker from https://docs.docker.com/get-docker/"
    exit 1
fi
echo "Found: $(docker --version)"

# Check if docker-compose is installed
if ! command -v docker-compose &> /dev/null; then
    echo "docker-compose is not installed. Installing..."
    if [ "$PKG_MANAGER" = "apt" ]; then
        sudo apt-get install -y docker-compose
    elif [ "$PKG_MANAGER" = "yum" ] || [ "$PKG_MANAGER" = "dnf" ]; then
        sudo $PKG_MANAGER install -y docker-compose
    fi
fi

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

# Install system dependencies for Playwright
echo "Installing system dependencies for Playwright..."
if [ "$PKG_MANAGER" = "apt" ]; then
    sudo apt-get install -y $(python3 -m playwright install-deps chromium 2>&1 | grep -oP 'sudo apt-get install -y \K.*' || echo "libnss3 libnspr4 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 libasound2")
elif [ "$PKG_MANAGER" = "yum" ] || [ "$PKG_MANAGER" = "dnf" ]; then
    sudo $PKG_MANAGER install -y nss atk at-spi2-atk cups-libs libdrm libxkbcommon libXcomposite libXdamage libXfixes libXrandr mesa-libgbm alsa-lib
fi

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

