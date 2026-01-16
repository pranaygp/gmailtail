# Inbox Cleanup Workflows

Step-by-step workflows for cleaning up Gmail inbox using gmailtail.

## Cleanup Session Best Practices

1. **Be conservative** - Only archive what the user explicitly requests
2. **Summarize changes** - Report what was archived after each batch
3. **Track progress** - Keep a running count of archived vs remaining

## Quick Cleanup Commands

### Archive by Sender

```bash
# Archive all from a sender (remember in:inbox!)
gmailtail --query "from:marketing@company.com in:inbox" --archive --max-messages 100

# Archive with loop for large volumes
gmailtail --query "from:newsletter@spam.com in:inbox" --archive --loop
```

### Bulk Archive Patterns

```bash
# Archive old promotional emails
gmailtail --query "category:promotions in:inbox older_than:30d" --archive --loop

# Archive read notifications
gmailtail --query "from:notifications@ in:inbox is:read" --archive --loop

# Archive GitHub CI notifications
gmailtail --query "from:notifications@github.com subject:succeeded in:inbox" --archive --max-messages 100
gmailtail --query "from:notifications@github.com subject:cancelled in:inbox" --archive --max-messages 100
```

### Unsubscribe Workflow

```bash
# Find newsletters to unsubscribe from
gmailtail --query "unsubscribe in:inbox" --format json-lines --once --max-messages 100 | \
  jq -r '.from.email' | sort | uniq -c | sort -rn

# Unsubscribe from specific sender
gmailtail --query "from:newsletter@company.com in:inbox" --unsubscribe --max-messages 5
```

## Transactional vs Marketing

**CRITICAL: Check before creating auto-archive filters!**

### DO NOT auto-archive (transactional emails):
- **DoorDash, Uber, Lyft** - Order confirmations, receipts
- **Amazon** - Order updates, delivery notifications
- **Banks** - Transaction alerts, security notices
- **Airlines** - Booking confirmations, flight updates

### Safe to auto-archive (pure marketing):
- Marketing-only domains (promos@, marketing@, newsletter@)
- Social media notifications
- App engagement emails ("You have new matches!")
- Promotional newsletters you never read

### Mixed senders (prefer unsubscribe):
- **Starbucks, Zipcar** - Mix of receipts + marketing
- **Retail stores** - Order confirmations + promotional
- **SaaS products** - Important alerts + feature announcements

**Rule: When in doubt, unsubscribe instead of filter.**

## Cleanup Workflow Template

```bash
# 1. Cache inbox data
gmailtail --query "in:inbox" --format json-lines --once --max-messages 5000 2>/dev/null > /tmp/inbox.jsonl

# 2. Identify top senders
cat /tmp/inbox.jsonl | jq -r '.from.email' | sort | uniq -c | sort -rn | head -30

# 3. Review each high-volume sender
gmailtail --query "from:sender@example.com in:inbox" --show --max-messages 3

# 4. Archive if appropriate
gmailtail --query "from:sender@example.com in:inbox" --archive --loop

# 5. Or create filter for future
gmailtail --create-filter "sender@example.com" --filter-label "Marketing" --filter-archive
```

## Progress Tracking

After each cleanup action, report:
- Emails archived this batch
- Running total archived this session
- Estimated remaining inbox count
