# gmailtail

A command-line tool to monitor Gmail messages and output them as JSON, designed for automation, monitoring, and integration with other tools.

Why: [My Blog](https://me.0xffff.me/gmailtail.html)

## Features

-  **Real-time monitoring** - Continuous monitoring of new emails with `--tail` mode
-  **Flexible filtering** - Filter by sender, subject, labels, attachments, and more
-  **Checkpoint support** - Resume monitoring from where you left off
-  **Multiple output formats** - JSON, JSON Lines, and compact formats
-  **Configuration files** - YAML configuration for complex setups
-  **Gmail search syntax** - Full support for Gmail's powerful search queries
-  **Easy authentication** - Support for OAuth2 and service accounts
-  **Interactive REPL mode** - Interactive shell for exploring and querying emails
-  **Write operations** - Archive, mark read/unread, trash, star, and manage labels
-  **Batch actions** - Perform operations on multiple messages at once via CLI
-  **Label management** - Create, delete, and apply labels programmatically
-  **Human-readable display** - View emails in formatted, easy-to-read output with `--show`
-  **Attachment downloads** - Download email attachments directly to disk

## Quick Start

1. **Install using uv (recommended):**
   ```bash
   # Install uv if you haven't already
   curl -LsSf https://astral.sh/uv/install.sh | sh
   
   # Clone and setup the project
   git clone https://github.com/c4pt0r/gmailtail.git
   cd gmailtail
   uv sync
   ```

2. **Set up Google API credentials:**
   - Go to [Google Cloud Console](https://console.cloud.google.com/)
   - Create a new project or select an existing one
   - Enable the Gmail API
   - Create credentials (OAuth 2.0 Client ID for desktop applications)
   - Download the credentials JSON file

3. **Run gmailtail:**
   ```bash
   # Start in tail mode (continuous monitoring)
   uv run gmailtail --credentials credentials.json --tail
   
   # Or start in interactive REPL mode
   uv run gmailtail --credentials credentials.json --repl
   ```

## Installation

### Using uv (recommended)
```bash
# Clone the repository
git clone https://github.com/c4pt0r/gmailtail.git
cd gmailtail

# Install dependencies and create virtual environment
uv sync

# Install in development mode
uv pip install -e .
```


## Usage Examples

### Basic monitoring
```bash
# Monitor all new emails
gmailtail --tail

# Monitor emails from specific sender
gmailtail --from "noreply@github.com" --tail

# Monitor with Gmail search query
gmailtail --query "subject:alert OR subject:error" --tail
```

### Filtering options
```bash
# Monitor unread emails only
gmailtail --unread-only --tail

# Monitor emails with attachments
gmailtail --has-attachment --include-attachments --tail

# Monitor specific labels
gmailtail --label important --label work --tail

# Monitor since specific date
gmailtail --since "2025-01-01T00:00:00Z" --tail
```

### Output formats
```bash
# Pretty JSON output
gmailtail --format json --pretty --tail

# JSON Lines format (one JSON per line)
gmailtail --format json-lines --tail

# Compact format
gmailtail --format compact --tail

# Include email body
gmailtail --include-body --max-body-length 500 --tail

# Custom fields only
gmailtail --fields "id,subject,from,timestamp" --tail

# Human-readable display with full body
gmailtail --query "from:important@company.com" --show

# Download attachments from matching emails
gmailtail --query "from:invoices@vendor.com has:attachment" --download-attachments ./downloads
```

### Checkpoint management
```bash
# Resume from last checkpoint
gmailtail --resume --tail

# Reset checkpoint and start fresh
gmailtail --reset-checkpoint --tail

# Custom checkpoint file
gmailtail --checkpoint-file ./my-checkpoint --tail
```

### Configuration file
```bash
# Use configuration file
gmailtail --config-file gmailtail.yaml

# Example configuration file
cp gmailtail.yaml.example gmailtail.yaml
# Edit gmailtail.yaml as needed
gmailtail --config-file gmailtail.yaml
```

### Advanced usage with jq

```bash
# Extract only sender email and subject
gmailtail --format json-lines --tail | jq -r '.from.email + ": " + .subject'

# Filter emails by specific sender and get only timestamps
gmailtail --format json-lines --tail | jq -r 'select(.from.email == "noreply@github.com") | .timestamp'

# Count emails by sender
gmailtail --format json-lines --once | jq -r '.from.email' | sort | uniq -c | sort -nr

# Get all unique labels across emails
gmailtail --format json-lines --once | jq -r '.labels[]?' | sort | uniq

# Extract emails with attachments and show attachment info
gmailtail --format json-lines --include-attachments --tail | jq 'select(.attachments | length > 0) | {subject, from: .from.email, attachments: [.attachments[].filename]}'

# Monitor for urgent emails and send desktop notifications (macOS)
gmailtail --query "label:urgent OR subject:urgent" --format json-lines --tail | jq -r '.subject' | while read subject; do osascript -e "display notification \"$subject\" with title \"Urgent Email\""; done

# Extract email body text and save to files
gmailtail --include-body --format json-lines --once | jq -r '"\(.id).txt|\(.body // .snippet)"' | while IFS='|' read filename content; do echo "$content" > "$filename"; done

# Monitor GitHub notifications and extract PR/issue numbers
gmailtail --from "notifications@github.com" --format json-lines --tail | jq -r 'select(.subject | test("Pull Request|Issue")) | .subject | capture(".*#(?<number>[0-9]+).*") | .number'

# Create a summary of daily email activity
gmailtail --since "$(date -d 'today' '+%Y-%m-%dT00:00:00Z')" --format json-lines --once | jq -r '[group_by(.from.email) | .[] | {sender: .[0].from.email, count: length}] | sort_by(.count) | reverse'

# Monitor for emails with specific keywords in body and alert
gmailtail --include-body --format json-lines --tail | jq -r 'select(.body | test("error|fail|alert"; "i")) | "ALERT: \(.from.email) - \(.subject)"'

# Extract and format meeting invitations
gmailtail --query "has:attachment filename:ics" --include-attachments --format json-lines --tail | jq '{meeting: .subject, organizer: .from.email, time: .timestamp, location: (.body | capture("Location:.*(?<loc>.*)")? | .loc // "N/A")}'
```

## Interactive REPL Mode

The REPL (Read-Eval-Print Loop) mode provides an interactive shell for exploring and querying your Gmail account. This is perfect for ad-hoc email searches, debugging filters, and exploring your email data.

### Starting REPL Mode

```bash
# Start REPL with OAuth2 credentials
gmailtail --credentials credentials.json --repl

# Start REPL with configuration file
gmailtail --config-file gmailtail.yaml --repl
```

### REPL Commands

Once in REPL mode, you can use these commands:

#### Basic Email Operations
```
# List emails from current label (default: 10 emails)
gmailtail> ls

# List 20 emails from current label
gmailtail> ls 20

# List emails from specific label
gmailtail> ls INBOX

# List 15 emails from specific label
gmailtail> ls work 15

# List only unread emails (new improved syntax)
gmailtail> ls --unread

# List 5 unread emails from specific label
gmailtail> ls --unread important 5

# Show recent emails from INBOX (alias for ls)
gmailtail> tail

# Show 10 recent emails from a specific label
gmailtail> tail work 10

# Show unread emails from INBOX
gmailtail> unread

# Show 5 unread emails from a specific label
gmailtail> unread important 5

# Execute a Gmail search query
gmailtail> query from:noreply@github.com subject:pull
```

#### The ls Command (Enhanced Email Listing)

The `ls` command is the primary way to list emails in REPL mode. It supports flexible syntax and improved unread email handling:

```
# Basic usage
ls                        # List 10 emails from current label
ls 20                     # List 20 emails from current label

# Specify label and limit
ls INBOX                  # List 10 emails from INBOX
ls work 15                # List 15 emails from work label
ls important 5            # List 5 emails from important label

# Unread emails (new improved syntax)
ls --unread               # List unread emails from current label
ls -u                     # Short form for --unread
ls --unread 20            # List 20 unread emails from current label
ls --unread INBOX         # List unread emails from INBOX  
ls --unread work 10       # List 10 unread emails from work label

# Handle numeric labels (use quotes)
ls "123"                  # List emails from label named "123"
ls "123" 5                # List 5 emails from label "123"

# Mixed arguments (intelligent parsing)
ls 15 work                # List 15 emails from work (number first)
ls work 15                # List 15 emails from work (label first)
```

**Note**: The `ls` command intelligently parses arguments based on their type (numeric vs text), making it more flexible than the original implementation.

#### Account Information
```
# Show your Gmail profile info
gmailtail> profile

# List all available labels
gmailtail> labels

# Show current configuration
gmailtail> config
```

#### Navigation
```
# Show help for all commands
gmailtail> help

# Exit REPL
gmailtail> exit
# or
gmailtail> quit
# or press Ctrl+D
```

### REPL Examples

```bash
$ gmailtail --credentials credentials.json --repl

Welcome to gmailtail REPL mode. Type 'help' for commands.

gmailtail(INBOX)> ls 3

=== Showing 3 recent emails from INBOX ===

 1. [18c5b2a4f2e1d8f0] [2025-01-15 10:30:25] GitHub <noreply@github.com>     | New pull request assigned to you
 2. [18c5b2a4f2e1d8f1] [2025-01-15 09:45:12] JIRA <noreply@jira.com>        | Issue updated: Bug in login system  
 3. [18c5b2a4f2e1d8f2] [2025-01-15 08:20:30] Slack <noreply@slack.com>      | You have 5 new mentions

gmailtail(INBOX)> ls --unread important 2

=== Found 2 unread emails in important ===

 1. [18c5b2a4f2e1d8f3] [2025-01-15 11:00:00] Monitor <alerts@monitor.com>   | Database connection alert
 2. [18c5b2a4f2e1d8f4] [2025-01-15 10:30:00] System <system@server.com>    | Server maintenance scheduled

gmailtail(INBOX)> ls work 5

=== Showing 5 recent emails from work ===

 1. [18c5b2a4f2e1d8f5] [2025-01-15 12:00:00] Boss <boss@company.com>        | Team meeting at 2 PM
 2. [18c5b2a4f2e1d8f6] [2025-01-15 11:30:00] HR <hr@company.com>           | New policy update
 3. [18c5b2a4f2e1d8f7] [2025-01-15 11:15:00] Dev Team <dev@company.com>    | Code review required
 4. [18c5b2a4f2e1d8f8] [2025-01-15 10:45:00] PM <pm@company.com>           | Sprint planning notes
 5. [18c5b2a4f2e1d8f9] [2025-01-15 10:00:00] IT <it@company.com>           | System maintenance window

gmailtail(INBOX)> query subject:alert OR subject:error

=== Found 2 messages ===

 1. [18c5b2a4f2e1d8fa] [2025-01-15 11:15:00] Monitor <alerts@monitor.com>   | Database connection alert
 2. [18c5b2a4f2e1d8fb] [2025-01-15 10:00:00] System <system@server.com>    | Error in backup process

gmailtail(INBOX)> use work
Switched to label: work

gmailtail(work)> ls

=== Showing 10 recent emails from work ===

 1. [18c5b2a4f2e1d8fc] [2025-01-15 12:30:00] Client <client@external.com>   | Project update request
 2. [18c5b2a4f2e1d8fd] [2025-01-15 12:15:00] Boss <boss@company.com>        | Budget approval needed
 ... (8 more emails)

gmailtail(work)> profile
Email: john.doe@example.com
Messages Total: 15247
Threads Total: 8932
History ID: 1234567890

gmailtail(work)> labels
Available labels:
  INBOX (INBOX)
  SENT (SENT)
  DRAFT (DRAFT)
  important (Label_1)
  work (Label_2)
  personal (Label_3)
  
gmailtail(work)> exit
Goodbye!
```

### REPL Output Format

The REPL uses a human-readable compact format that shows:
- **Timestamp**: When the email was received
- **Sender**: Name (if available) or email address
- **Subject**: Email subject (truncated if too long)

This format is optimized for quick scanning and readability in the terminal.

## Command Line Options

### Authentication
- `--credentials PATH` - OAuth2 credentials file path
- `--auth-token PATH` - Service account authentication token file path
- `--cached-auth-token PATH` - Cached authentication token file path (default: `~/.gmailtail/tokens`)

### Filtering
- `--query QUERY` - Gmail search query syntax
- `--from EMAIL` - Filter by sender email
- `--to EMAIL` - Filter by recipient email
- `--subject PATTERN` - Filter by subject (regex supported)
- `--label LABEL` - Filter by label (can be used multiple times)
- `--has-attachment` - Only emails with attachments
- `--unread-only` - Only unread emails
- `--since DATETIME` - Start from specified time (ISO 8601)

### Output
- `--format FORMAT` - Output format: json, json-lines, compact
- `--fields FIELDS` - Comma-separated list of fields to include
- `--include-body` - Include email body in output
- `--include-attachments` - Include attachment information
- `--max-body-length N` - Maximum body length (default: 1000)
- `--pretty` - Pretty-print JSON output
- `--show` - Display emails in human-readable format with full body content
- `--download-attachments DIR` - Download attachments from matching emails to specified directory

### Monitoring
- `--tail, -f` - Continuous monitoring (like `tail -f`)
- `--repl` - Start interactive REPL mode
- `--once` - Run once and exit
- `--poll-interval N` - Polling interval in seconds (default: 30)
- `--batch-size N` - Messages per batch (default: 10)
- `--max-messages N` - Maximum messages to process

### Checkpoint
- `--checkpoint-file PATH` - Checkpoint file path
- `--checkpoint-interval N` - Save interval in seconds (default: 60)
- `--resume` - Resume from last checkpoint
- `--reset-checkpoint` - Reset checkpoint

### Write Operations (Batch Actions)
- `--archive` - Archive all matching messages (remove from INBOX)
- `--mark-read` - Mark all matching messages as read
- `--mark-unread` - Mark all matching messages as unread
- `--trash` - Move all matching messages to trash
- `--star` - Star all matching messages
- `--unstar` - Unstar all matching messages
- `--add-label LABEL` - Add a label to all matching messages
- `--remove-label LABEL` - Remove a label from all matching messages

### Other
- `--verbose, -v` - Verbose output mode
- `--quiet` - Quiet mode, only output email JSON
- `--log-file PATH` - Log file path
- `--config-file PATH` - Configuration file path
- `--dry-run` - Simulate run without actual processing

## Write Operations Examples

gmailtail now supports write operations to manage your inbox programmatically.

### Batch Operations via CLI

```bash
# Archive all GitHub notifications
gmailtail --query "from:notifications@github.com" --archive --max-messages 100

# Mark all promotional emails as read
gmailtail --query "category:promotions" --mark-read --max-messages 500

# Add a label to messages from a specific sender
gmailtail --from "important@company.com" --add-label "Work/Important"

# Move old newsletters to trash
gmailtail --query "from:newsletter@example.com older_than:30d" --trash

# Star all unread messages from your boss
gmailtail --from "boss@company.com" --unread-only --star

# Dry run to see what would be affected
gmailtail --query "is:unread category:social" --archive --dry-run
```

### REPL Write Commands

In REPL mode, you can manage individual messages:

```
# Archive a message
gmailtail> archive 18c5b2a4f2e1d8f0

# Archive multiple messages
gmailtail> archive 18c5b2a4f2e1d8f0 18c5b2a4f2e1d8f1

# Mark as read/unread
gmailtail> markread 18c5b2a4f2e1d8f0
gmailtail> markunread 18c5b2a4f2e1d8f0

# Star/unstar messages
gmailtail> star 18c5b2a4f2e1d8f0
gmailtail> unstar 18c5b2a4f2e1d8f0

# Move to trash
gmailtail> trash 18c5b2a4f2e1d8f0

# Add/remove labels
gmailtail> label 18c5b2a4f2e1d8f0 "My Custom Label"
gmailtail> unlabel 18c5b2a4f2e1d8f0 "My Custom Label"

# Create/delete labels
gmailtail> mklabel "New Label"
gmailtail> rmlabel "Old Label"

# Mark as important/not important
gmailtail> important 18c5b2a4f2e1d8f0
gmailtail> unimportant 18c5b2a4f2e1d8f0
```

## Output Format

### JSON Format
```json
{
  "id": "18234567890abcdef",
  "threadId": "18234567890abcdef",
  "timestamp": "2025-07-01T10:30:00Z",
  "subject": "GitHub notification",
  "from": {
    "name": "GitHub",
    "email": "noreply@github.com"
  },
  "to": [
    {
      "name": "John Doe",
      "email": "john@example.com"
    }
  ],
  "labels": ["INBOX", "UNREAD"],
  "snippet": "You have a new pull request...",
  "body": "Full email body here...",
  "attachments": [
    {
      "filename": "report.pdf",
      "mimeType": "application/pdf",
      "size": 1024
    }
  ]
}
```

## Use Cases

- **Monitoring systems** - Alert on specific email patterns
- **Automation workflows** - Trigger actions based on email content
- **Data analysis** - Collect email metrics and statistics
- **Integration** - Feed email data into other tools and systems
- **Backup** - Archive important emails in structured format
- **CI/CD** - Monitor build notifications and alerts
- **Interactive exploration** - Use REPL mode for ad-hoc email searches and account exploration
- **Filter debugging** - Test and refine Gmail search queries interactively
- **Inbox cleanup** - Batch archive, trash, or organize old emails
- **AI-powered email management** - Use with Claude or other AI assistants to intelligently process your inbox
- **Automated labeling** - Apply labels to messages based on custom criteria
- **Newsletter management** - Bulk unsubscribe or archive promotional emails

## Configuration File

Create a `gmailtail.yaml` file for complex configurations:

```yaml
# Authentication settings
auth:
  credentials_file: ~/.config/gmailtail/credentials.json
  # auth_token: ~/.config/gmailtail/service-account.json
  cached_auth_token: ~/.config/gmailtail/tokens

# Email filtering settings
filters:
  query: "label:important"
  # from: "noreply@github.com"
  # to: "me@example.com"
  # subject: "alert|error|warning"
  # labels: ["important", "inbox"]
  # has_attachment: true
  unread_only: true
  # since: "2025-01-01T00:00:00Z"

# Output formatting
output:
  format: json-lines
  include_body: true
  include_attachments: true
  max_body_length: 500
  pretty: false
  # fields: ["id", "subject", "from", "timestamp", "labels"]

# Monitoring behavior
monitoring:
  poll_interval: 60
  batch_size: 20
  tail: true
  # max_messages: 1000

# Checkpoint settings
checkpoint:
  checkpoint_file: ~/.config/gmailtail/checkpoint
  checkpoint_interval: 120
  resume: true

# Logging
verbose: false
quiet: false
# log_file: ~/.config/gmailtail/gmailtail.log
```

## Authentication Setup

### OAuth2 (Recommended for personal use)

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create or select a project
3. Enable Gmail API
4. Go to "Credentials" → "Create Credentials" → "OAuth 2.0 Client ID"
5. Choose "Desktop application"
6. Download the JSON file
7. Use with `--credentials path/to/credentials.json`

### Service Account (For server/automated environments)

1. In Google Cloud Console, go to "Credentials"
2. Create "Service Account"
3. Download the JSON key file
4. Use with `--service-account path/to/service-account.json`

Note: Service accounts need domain-wide delegation for Gmail access.

## Development

### Setup development environment
```bash
# Clone the repository
git clone https://github.com/c4pt0r/gmailtail.git
cd gmailtail

# Install with development dependencies
uv sync --extra dev

# Install pre-commit hooks
uv run pre-commit install
```

### Running tests
```bash
# Run all tests
uv run pytest

# Run tests with coverage
uv run pytest --cov=gmailtail

# Run specific test file
uv run pytest tests/test_config.py
```

### Code formatting and linting
```bash
# Format code with black
uv run black .

# Sort imports with isort
uv run isort .

# Run flake8 linting
uv run flake8 gmailtail/

# Run mypy type checking
uv run mypy gmailtail/
```



## License

MIT License - see LICENSE file for details.

