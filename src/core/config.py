"""Configuration management for the automation system"""

import os
from typing import Optional
from dataclasses import dataclass


@dataclass
class Config:
    """Application configuration"""
    
    # NST Browser settings
    nst_browser_url: str = os.getenv("NST_BROWSER_URL", "ws://localhost:3000")
    nst_browser_http_url: str = os.getenv("NST_BROWSER_HTTP_URL", "http://localhost:3000")
    
    # WebSocket endpoints
    profile_data_ws_url: str = os.getenv("PROFILE_DATA_WS_URL", "ws://localhost:8001")
    consuming_apps_ws_url: str = os.getenv("CONSUMING_APPS_WS_URL", "ws://localhost:8002")
    state_transfer_ws_url: str = os.getenv("STATE_TRANSFER_WS_URL", "ws://localhost:8003")
    
    # Database settings
    database_url: str = os.getenv("DATABASE_URL", "postgresql://user:password@localhost:5432/elite_singles")
    
    # Development settings
    dev_mode: bool = os.getenv("DEV_MODE", "false").lower() == "true"
    headless: bool = not (os.getenv("DEV_MODE", "false").lower() == "true")
    
    # Browser settings
    browser_timeout: int = int(os.getenv("BROWSER_TIMEOUT", "30000"))
    page_timeout: int = int(os.getenv("PAGE_TIMEOUT", "30000"))
    
    # Message monitoring
    pixel_check_interval: float = float(os.getenv("PIXEL_CHECK_INTERVAL", "1.0"))
    dom_check_interval: float = float(os.getenv("DOM_CHECK_INTERVAL", "0.5"))
    
    # Retry settings
    max_retries: int = int(os.getenv("MAX_RETRIES", "3"))
    retry_delay: float = float(os.getenv("RETRY_DELAY", "2.0"))


# Global config instance
config = Config()

