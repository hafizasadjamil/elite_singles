# elite_singles Browser Automation

A development environment for automating elite_singles using Playwright with NST Browser. This project is organized into 5 developer sections to minimize merge conflicts.

## Architecture

- **Language**: Python with Playwright
- **Browser**: NST Browser (nstbrowser/browserless Docker container)
- **Communication**: WebSockets for profile data input/output and state transfer
- **Database**: External database for profile storage
- **Deployment**: Kubernetes-ready, single NST Browser instance per node, multiple tabs (profiles)

## Quick Setup

### Windows
```powershell
.\setup\setup_windows.ps1
```

### macOS
```bash
chmod +x setup/setup_macos.sh
./setup/setup_macos.sh
```

### Linux
```bash
chmod +x setup/setup_linux.sh
./setup/setup_linux.sh
```

## Quick Demo

Test the connection between the script and NST Browser:

```bash
# Activate virtual environment
# Windows:
.\venv\Scripts\Activate.ps1

# macOS/Linux:
source venv/bin/activate

# Run demo
python quick_demo/hello_world_demo.py
```

This will open a tab in NST Browser and type "Hello world" using keyboard automation.

## Development Mode

To disable headless mode and see what's happening in the browser, set `DEV_MODE=true` in your `.env` file:

```env
DEV_MODE=true
```

This will run the browser in headful mode so you can observe the automation.

## Project Structure

```
elite_singles-web/
├── setup/                    # Setup scripts by OS
├── src/
│   ├── core/                 # Core infrastructure
│   ├── profile_creation/     # Developer 1: Profile Creation
│   ├── profile_editing/      # Developer 2: Profile Editing
│   ├── swiping/              # Developer 3: Swiping
│   ├── prospect_info/        # Developer 4: Prospect Info
│   ├── messaging/            # Developer 5: Messaging/Posting
│   └── main.py              # Main orchestration
├── quick_demo/              # Quick demo scripts
├── k8s/                     # Kubernetes configurations
└── README.md
```

## Developer Quick Start Guides

### Developer 1: Profile Creation

**Location**: `src/profile_creation/`

**Files**:
- `profile_creator.py` - Main `ProfileCreator` class
- `creation_steps.py` - Step-by-step creation logic
- `obstacle_handler.py` - Handles obstacles (CAPTCHA, verification, etc.)
- `validators.py` - Profile validation

**First Steps**:

1. **Understand the flow**:
   ```python
   from src.profile_creation import ProfileCreator
   from src.core.database import Database
   
   # ProfileCreator is initialized with:
   # - page: Playwright page instance
   # - profile_data: Dictionary with profile information
   # - database: Database instance
   creator = ProfileCreator(page, profile_data, database)
   success = await creator.create_profile()
   ```

2. **Start with `creation_steps.py`**:
   - Modify `fill_basic_info()` to handle your specific form fields
   - Update selectors to match elite_singles's actual HTML structure
   - Test each step individually

3. **Handle obstacles in `obstacle_handler.py`**:
   - Add detection for new obstacle types
   - The state transfer will automatically handle sending to headful browser

4. **Test your changes**:
   - Set `DEV_MODE=true` in `.env` to see the browser
   - Run the main application and watch profile creation

**Key Methods to Implement**:
- `CreationSteps.fill_basic_info()` - Fill signup form
- `CreationSteps.complete_additional_steps()` - Complete profile setup
- `ObstacleHandler.check_for_obstacles()` - Detect obstacles
- `ProfileValidator.validate_profile_created()` - Verify success

---

### Developer 2: Profile Editing

**Location**: `src/profile_editing/`

**Files**:
- `profile_editor.py` - Main `ProfileEditor` class
- `settings_navigator.py` - Navigate to/from settings
- `field_updater.py` - Update specific fields
- `edit_validators.py` - Validate edits

**First Steps**:

1. **Understand the flow**:
   ```python
   from src.profile_editing import ProfileEditor
   from src.core.database import Database
   
   # ProfileEditor is initialized with:
   # - page: Playwright page instance
   # - profile_data: Updated profile data dictionary
   # - database: Database instance
   editor = ProfileEditor(page, profile_data, database)
   success = await editor.update_profile()
   ```

2. **Start with `settings_navigator.py`**:
   - Find the correct selectors for navigating to settings
   - Ensure you can reliably return to dashboard after editing

3. **Implement field updates in `field_updater.py`**:
   - Add handlers for each field type (bio, age, location, interests, etc.)
   - Use multiple selector strategies for reliability

4. **Test navigation**:
   - Set `DEV_MODE=true` to see the browser
   - Test navigating to settings and back

**Key Methods to Implement**:
- `SettingsNavigator.navigate_to_settings()` - Go to settings page
- `FieldUpdater.update_field()` - Update individual fields
- `FieldUpdater._update_bio()`, `_update_age()`, etc. - Field-specific handlers

---

### Developer 3: Swiping

**Location**: `src/swiping/`

**Files**:
- `swipe_manager.py` - Main `SwipeManager` class
- `preference_matcher.py` - Match preferences to profiles
- `swipe_actions.py` - Yes/no swipe logic
- `daily_limit_tracker.py` - Track daily swipe limits

**First Steps**:

1. **Understand the flow**:
   ```python
   from src.swiping import SwipeManager
   from src.core.database import Database
   
   # SwipeManager is initialized with:
   # - page: Playwright page instance
   # - preferences: User preferences dictionary
   # - database: Database instance
   swipe_manager = SwipeManager(page, preferences, database)
   await swipe_manager.start_swiping(profile_id)
   ```

2. **Start with `swipe_actions.py`**:
   - Find selectors for Like/Pass buttons
   - Implement reliable swipe detection
   - Handle match modals

3. **Implement preference matching in `preference_matcher.py`**:
   - Add your matching logic (age, distance, interests, etc.)
   - Return `True` for swipe yes, `False` for swipe no

4. **Test swiping**:
   - Set `DEV_MODE=true` to see the browser
   - Test swiping on a few profiles

**Key Methods to Implement**:
- `SwipeActions.swipe_yes()` / `swipe_no()` - Perform swipes
- `SwipeActions.get_current_profile_info()` - Extract profile data
- `PreferenceMatcher.should_swipe_yes()` - Matching logic
- `DailyLimitTracker.get_remaining_swipes()` - Limit tracking

---

### Developer 4: Prospect Info

**Location**: `src/prospect_info/`

**Files**:
- `prospect_scraper.py` - Main `ProspectScraper` class
- `image_extractor.py` - Extract profile images
- `interest_parser.py` - Parse interests
- `description_parser.py` - Parse descriptions

**First Steps**:

1. **Understand the flow**:
   ```python
   from src.prospect_info import ProspectScraper
   
   # ProspectScraper is initialized with:
   # - page: Playwright page instance
   scraper = ProspectScraper(page)
   prospect_data = await scraper.scrape_profile(profile_id)
   # Returns: {images: [], interests: [], description: "", basic_info: {}}
   ```

2. **Start with `image_extractor.py`**:
   - Find all image selectors on profile pages
   - Extract both `src` attributes and CSS background images
   - Return list of image URLs

3. **Implement parsing in `interest_parser.py` and `description_parser.py`**:
   - Find where interests and descriptions are displayed
   - Extract text content reliably

4. **Test scraping**:
   - Set `DEV_MODE=true` to see the browser
   - Navigate to a profile and test scraping

**Key Methods to Implement**:
- `ImageExtractor.extract_images()` - Get all image URLs
- `InterestParser.parse_interests()` - Extract interests list
- `DescriptionParser.parse_description()` - Extract bio/description
- `ProspectScraper._extract_basic_info()` - Extract age, location, etc.

---

### Developer 5: Messaging/Posting

**Location**: `src/messaging/`

**Files**:
- `message_monitor.py` - Main `MessageMonitor` class
- `pixel_detector.py` - Pixel diff detection
- `dom_monitor.py` - DOM element monitoring
- `message_scraper.py` - Scrape message content
- `message_sender.py` - Send messages quickly

**First Steps**:

1. **Understand the flow**:
   ```python
   from src.messaging import MessageMonitor
   from src.core.websocket_server import ConsumingAppsWebSocketServer
   
   # MessageMonitor is initialized with:
   # - page: Playwright page instance
   # - profile_id: Profile ID
   # - websocket_server: WebSocket server instance
   monitor = MessageMonitor(page, profile_id, websocket_server)
   await monitor.start_monitoring()  # Runs continuously
   ```

2. **Start with `dom_monitor.py`**:
   - Find selectors for unread message indicators
   - Detect new messages in the message list
   - Get conversation elements with new messages

3. **Implement pixel detection in `pixel_detector.py`**:
   - Set up monitoring regions (message list area)
   - Compare screenshots to detect changes
   - Optionally check specific pixel coordinates

4. **Implement message scraping in `message_scraper.py`**:
   - Extract message text, timestamps, direction (sent/received)
   - Handle multiple messages in a conversation

5. **Implement fast sending in `message_sender.py`**:
   - Find message input field
   - Type message quickly (delay=0)
   - Send immediately

6. **Test messaging**:
   - Set `DEV_MODE=true` to see the browser
   - Test detecting new messages
   - Test sending messages

**Key Methods to Implement**:
- `DOMMonitor.check_for_new_messages()` - Detect new messages via DOM
- `PixelDetector.check_for_changes()` - Detect via pixel diff
- `MessageScraper.scrape_messages()` - Extract message content
- `MessageSender.send_message()` - Send message quickly

---

## Configuration

Copy `.env.example` to `.env` and configure:

```env
# NST Browser
NST_BROWSER_URL=ws://localhost:3000

# WebSocket Endpoints
PROFILE_DATA_WS_URL=ws://localhost:8001
CONSUMING_APPS_WS_URL=ws://localhost:8002
STATE_TRANSFER_WS_URL=ws://localhost:8003

# Database
DATABASE_URL=postgresql://user:password@localhost:5432/elite_singles

# Development
DEV_MODE=false  # Set to true to disable headless mode
```

## Running the Application

```bash
# Activate virtual environment
source venv/bin/activate  # or .\venv\Scripts\Activate.ps1 on Windows

# Run main application
python src/main.py
```

## Kubernetes Deployment

Deploy to Kubernetes using the configs in `k8s/`:

```bash
# Apply configurations
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/secret.yaml  # Create from secret.yaml.example first
kubectl apply -f k8s/nstbrowser-deployment.yaml
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
```

## Architecture Notes

- **Single NST Browser per node**: Each Kubernetes node runs one NST Browser instance
- **Multiple tabs per browser**: Each profile gets its own tab in the browser
- **State transfer**: When obstacles are encountered, state is transferred to a headful browser instance for resolution
- **WebSocket communication**: All profile data and messages flow through WebSockets
- **Database storage**: Profile data is stored in external database

## Troubleshooting

### NST Browser not connecting
- Ensure Docker is running: `docker ps`
- Check NST Browser logs: `docker-compose logs nst-browser`
- Verify port 3000 is accessible

### Browser automation not working
- Set `DEV_MODE=true` to see what's happening
- Check Playwright selectors match actual page structure
- Verify NST Browser is accessible at configured URL

### WebSocket connection issues
- Verify WebSocket endpoints are correct in `.env`
- Check firewall/network settings
- Ensure services are running and accessible

## Contributing

Each developer works in their own section to minimize merge conflicts:
- Developer 1: `src/profile_creation/`
- Developer 2: `src/profile_editing/`
- Developer 3: `src/swiping/`
- Developer 4: `src/prospect_info/`
- Developer 5: `src/messaging/`

Avoid modifying other developers' sections unless coordinating changes.
#   e l i t e _ s i n g l e s  
 