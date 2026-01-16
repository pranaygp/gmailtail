# Gmail Filter Management

Create and manage Gmail filters using gmailtail for automated inbox organization.

## Filter Types

### Auto-Archive + Label
Emails skip inbox but are labeled for later review:
```bash
gmailtail --create-filter "marketing@company.com" --filter-label "Marketing" --filter-archive
```

### Label Only (Keep in Inbox)
Emails stay in inbox but get labeled:
```bash
gmailtail --create-filter "important@company.com" --filter-label "Important"
```

### Auto-Star
Automatically star matching emails:
```bash
gmailtail --create-filter "boss@company.com" --filter-star
```

## Common Filter Patterns

### By Sender
```bash
# Single sender
gmailtail --create-filter "notifications@github.com" --filter-label "GitHub" --filter-archive

# Domain pattern
gmailtail --create-filter "@newsletter.company.com" --filter-label "Newsletters" --filter-archive
```

### By Subject
```bash
# Subject contains
gmailtail --create-filter "subject:weekly digest" --filter-label "Digests" --filter-archive
```

### Combined Criteria
```bash
# From sender with specific subject
gmailtail --create-filter "from:alerts@bank.com subject:transaction" --filter-label "Finance/Alerts"
```

## Filter Management

### List Existing Filters
```bash
gmailtail --list-filters
```

### Delete a Filter
```bash
gmailtail --delete-filter "filter_id_here"
```

## Best Practices

### 1. Start with Archive, Monitor, Adjust
```bash
# First, archive existing emails
gmailtail --query "from:sender@example.com in:inbox" --archive --loop

# Then create filter for future
gmailtail --create-filter "sender@example.com" --filter-label "Category" --filter-archive
```

### 2. Use Specific Labels
Create a hierarchy for organization:
- `GitHub/CI` - CI notifications
- `GitHub/PRs` - PR activity
- `Finance/Alerts` - Transaction alerts
- `Finance/Statements` - Monthly statements

### 3. Review Before Filtering

Always check sender content before creating auto-archive:
```bash
# Sample recent emails from sender
gmailtail --query "from:sender@example.com" --show --max-messages 5
```

### 4. Prefer Unsubscribe for Mixed Senders

If a sender sends both important and promotional emails:
```bash
# Don't filter - unsubscribe from marketing instead
gmailtail --query "from:mixed-sender@company.com in:inbox" --unsubscribe --max-messages 1
```

## Filter Decision Tree

```
Is this sender purely promotional?
├─ Yes → Auto-archive filter safe
└─ No → Does sender send transactional emails?
         ├─ Yes (receipts, confirmations) → Do NOT filter, unsubscribe instead
         └─ No → Is content consistently low-priority?
                  ├─ Yes → Auto-archive filter safe
                  └─ No → Label-only filter (keep in inbox)
```

## Recommended Filter Categories

| Category | Auto-Archive? | Examples |
|----------|---------------|----------|
| CI/Build notifications | Yes | GitHub Actions, CircleCI |
| Marketing newsletters | Yes | Company promos, product updates |
| Social notifications | Yes | LinkedIn, Twitter, Facebook |
| Finance alerts | No (label only) | Bank transactions, fraud alerts |
| Order confirmations | No (label only) | Amazon, food delivery |
| Calendar/Events | No (label only) | Meeting invites, event reminders |
