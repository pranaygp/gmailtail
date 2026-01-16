# Inbox Analysis Guide

## CRITICAL: Cache Data First

**ALWAYS cache gmailtail output before running multiple analyses.** The Gmail API is slow - don't hit it repeatedly.

```bash
# WRONG - Hits Gmail API multiple times (very slow)
gmailtail --query "in:inbox" --format json-lines --once --max-messages 5000 | jq '.from.email' | sort | uniq -c
gmailtail --query "in:inbox" --format json-lines --once --max-messages 5000 | jq '.date' | ...

# CORRECT - Cache once, analyze many times (fast)
gmailtail --query "in:inbox" --format json-lines --once --max-messages 5000 2>/dev/null > /tmp/emails.jsonl
cat /tmp/emails.jsonl | jq -r '.from.email' | sort | uniq -c | sort -rn | head -50
cat /tmp/emails.jsonl | jq -r '.date' | ...
```

**When to cache:**
- Multiple jq/grep/sort commands on the same data
- Analyzing 500+ emails
- Building histograms or aggregate statistics

## Analysis Commands

After caching to `/tmp/emails.jsonl`:

```bash
# Top senders by count
cat /tmp/emails.jsonl | jq -r '.from.email' | sort | uniq -c | sort -rn | head -50

# Top domains
cat /tmp/emails.jsonl | jq -r '.from.email' | cut -d'@' -f2 | sort | uniq -c | sort -rn | head -30

# Emails by day of week
cat /tmp/emails.jsonl | jq -r '.date' | grep -oE '(Mon|Tue|Wed|Thu|Fri|Sat|Sun)' | sort | uniq -c

# Emails by month
cat /tmp/emails.jsonl | jq -r '.date' | grep -oE '[A-Z][a-z]{2} [0-9]{4}' | sort | uniq -c | sort -k2

# Count total
wc -l < /tmp/emails.jsonl

# Unique senders
cat /tmp/emails.jsonl | jq -r '.from.email' | sort -u | wc -l
```

## Analysis Output Format

When presenting inbox analysis, use this format with histograms:

```markdown
## Current Unread Inbox: N emails

---

## Histogram: Emails by Month

```
Jan 2026  ████░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░   33
Dec 2025  █░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░    7
Nov 2025  ███████████████████████████████░░░░░░░░░░  481
```

---

## Histogram: Top 30 Senders

```
Sender1                    ████████████████████████████████████████  40
Sender2                    ███████████████████████████████████░░░░░  35
Sender3                    ████████████████████████████████░░░░░░░░  32
```

---

## Histogram: Top Domains

```
domain1.com                ████████████████████████████████████████  79
gmail.com                  ██████████████████████████████████████░░  75
domain2.com                ████████████████████████████████████░░░░  71
```

---

## Histogram: Emails by Day of Week

```
Monday     █████████████████████████████████████████████████████  502
Tuesday    ██████████████████████████████████████████████████████ 521
```

---

## By Category

| Category | Count | % | Key Senders |
|----------|-------|---|-------------|
| **Events** | X | X% | sender1, sender2 |
| **Finance** | X | X% | ... |
| **Marketing/Promos** | X | X% | ... |
| **Newsletters** | X | X% | ... |
| **Personal** | X | X% | ... |

---

## Quick Stats

- **N unread emails** in inbox
- **N unique senders**
- **N promotional emails** (X%)
- **Peak month:** Month Year (N emails)

---

## High-Impact Cleanup Targets

**Marketing spam to clean up (~N emails):**
- Sender1 (N) - category
- Sender2 (N) - category

**Keep:**
- Finance: list
- Business: list
- Personal: list

---

## Session Progress

- **Starting inbox:** ~N emails
- **Current inbox:** ~N emails
- **Archived this session:** ~N emails
```

## Generating Histograms

Use this bash pattern to generate ASCII histograms:

```bash
# Example: Generate sender histogram
cat /tmp/emails.jsonl | jq -r '.from.email' | sort | uniq -c | sort -rn | head -30 | \
  awk '{
    max = (NR==1) ? $1 : max;
    bar = "";
    len = int($1 * 40 / max);
    for(i=0; i<len; i++) bar = bar "█";
    for(i=len; i<40; i++) bar = bar "░";
    printf "%-30s %s %4d\n", $2, bar, $1
  }'
```
