#!/usr/bin/env python3
"""
Command line interface for gmailtail
"""

import os
import sys
import click
import yaml
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any

from . import __version__
from .config import Config
from .gmailtail import GmailTail


@click.command()
@click.version_option(version=__version__)

# Authentication options
@click.option('--credentials', type=click.Path(exists=True),
              help='OAuth2 credentials file path')
@click.option('--auth-token', type=click.Path(exists=True),
              help='Service account authentication token file path')
@click.option('--cached-auth-token', type=click.Path(),
              default=lambda: os.path.expanduser('~/.gmailtail/tokens'),
              help='Cached authentication token file path')
@click.option('--force-headless', is_flag=True,
              help='Force headless authentication mode (console-based)')
@click.option('--ignore-token', is_flag=True,
              help='Ignore cached authentication token and force re-authentication')

# Filter and query options
@click.option('--query', help='Gmail search query syntax')
@click.option('--label', multiple=True, help='Filter by label (can be used multiple times)')
@click.option('--from', 'from_email', help='Filter by sender email')
@click.option('--to', help='Filter by recipient email')
@click.option('--subject', help='Filter by subject pattern (regex supported)')
@click.option('--has-attachment', is_flag=True, help='Only monitor emails with attachments')
@click.option('--unread-only', is_flag=True, help='Only monitor unread emails')
@click.option('--since', help='Start from specified datetime (ISO 8601 format)')

# Checkpoint options
@click.option('--checkpoint-file', type=click.Path(),
              default=lambda: os.path.expanduser('~/.gmailtail/checkpoint'),
              help='Checkpoint file path')
@click.option('--checkpoint-interval', type=int, default=60,
              help='Checkpoint save interval in seconds')
@click.option('--resume', is_flag=True, help='Resume from last checkpoint')
@click.option('--reset-checkpoint', is_flag=True, help='Reset checkpoint and start from current time')

# Output format options
@click.option('--format', 'output_format', 
              type=click.Choice(['json', 'json-lines', 'compact']), 
              default='json', help='Output format')
@click.option('--fields', help='Output fields list (comma-separated)')
@click.option('--include-body', is_flag=True, help='Include email body')
@click.option('--include-attachments', is_flag=True, help='Include attachment information')
@click.option('--max-body-length', type=int,
              help='Maximum email body length in characters')
@click.option('--pretty', is_flag=True, help='Pretty-print JSON output')

# Monitoring options
@click.option('--poll-interval', type=int, default=30,
              help='Polling interval in seconds')
@click.option('--batch-size', type=int, default=10,
              help='Number of emails to fetch per batch')
@click.option('--tail', '-t', is_flag=True, help='Continuous monitoring mode (like tail -f)')
@click.option('--once', is_flag=True, help='Run once, do not continue monitoring')
@click.option('--max-messages', type=int, help='Maximum number of messages to process')

# Cache options
@click.option('--no-cache', is_flag=True, help='Disable caching entirely')
@click.option('--cache-file', type=click.Path(), help='Cache database file path')
@click.option('--cache-max-age-days', type=int, default=30, help='Maximum cache age in days')
@click.option('--clear-cache', is_flag=True, help='Clear cache before running')

# Write/Action options (batch operations on matching messages)
@click.option('--archive', 'do_archive', is_flag=True,
              help='Archive all matching messages (remove from INBOX)')
@click.option('--mark-read', 'do_mark_read', is_flag=True,
              help='Mark all matching messages as read')
@click.option('--mark-unread', 'do_mark_unread', is_flag=True,
              help='Mark all matching messages as unread')
@click.option('--trash', 'do_trash', is_flag=True,
              help='Move all matching messages to trash')
@click.option('--star', 'do_star', is_flag=True,
              help='Star all matching messages')
@click.option('--unstar', 'do_unstar', is_flag=True,
              help='Unstar all matching messages')
@click.option('--add-label', 'do_add_label',
              help='Add a label to all matching messages')
@click.option('--remove-label', 'do_remove_label',
              help='Remove a label from all matching messages')
@click.option('--loop', 'do_loop', is_flag=True,
              help='Keep processing until no more messages match (useful for large batch operations)')

# Filter management options
@click.option('--list-filters', is_flag=True, help='List all email filters')
@click.option('--create-filter', 'create_filter_from',
              help='Create auto-archive filter for sender (e.g., --create-filter newsletter@example.com)')
@click.option('--filter-label', help='Label to apply with --create-filter')
@click.option('--no-archive', 'filter_no_archive', is_flag=True,
              help='With --create-filter: create label-only filter (keep in inbox)')
@click.option('--delete-filter', help='Delete a filter by ID')

# Unsubscribe options
@click.option('--unsubscribe', 'do_unsubscribe', is_flag=True,
              help='Unsubscribe from matching senders (uses List-Unsubscribe header)')
@click.option('--unsubscribe-info', 'show_unsubscribe_info', is_flag=True,
              help='Show unsubscribe info for matching messages')

# Other options
@click.option('--verbose', '-v', is_flag=True, help='Verbose output mode')
@click.option('--quiet', is_flag=True, help='Quiet mode, only output email JSON')
@click.option('--show', 'do_show', is_flag=True,
              help='Display emails in human-readable format with full body content')
@click.option('--download-attachments', 'attachment_dir', type=click.Path(),
              help='Download attachments from matching emails to specified directory')
@click.option('--log-file', type=click.Path(), help='Log file path')
@click.option('--config-file', type=click.Path(exists=True), help='Configuration file path')
@click.option('--dry-run', is_flag=True, help='Simulate run without actual processing')
@click.option('--repl', '-i', is_flag=True, help='Enter interactive REPL mode')

def main(**kwargs):
    """
    gmailtail - Monitor Gmail messages and output them as JSON

    Examples:

        # Monitor all new emails
        gmailtail --tail

        # Monitor emails from specific sender
        gmailtail --from "noreply@github.com" --tail

        # Monitor with query and include body
        gmailtail --query "subject:alert OR subject:error" --include-body --tail

        # Resume from checkpoint
        gmailtail --resume --tail

        # Archive all GitHub notifications
        gmailtail --query "from:notifications@github.com" --archive --max-messages 100

        # Mark all promotional emails as read
        gmailtail --query "category:promotions" --mark-read --max-messages 50

        # Add label to matching messages
        gmailtail --query "from:important@company.com" --add-label "Work/Important"
    """
    try:
        # Load configuration
        config = Config.from_cli_args(**kwargs)

        # Check if any write operations are requested
        write_operations = {
            'archive': kwargs.get('do_archive', False),
            'mark_read': kwargs.get('do_mark_read', False),
            'mark_unread': kwargs.get('do_mark_unread', False),
            'trash': kwargs.get('do_trash', False),
            'star': kwargs.get('do_star', False),
            'unstar': kwargs.get('do_unstar', False),
            'add_label': kwargs.get('do_add_label'),
            'remove_label': kwargs.get('do_remove_label'),
        }

        has_write_operation = any([
            write_operations['archive'],
            write_operations['mark_read'],
            write_operations['mark_unread'],
            write_operations['trash'],
            write_operations['star'],
            write_operations['unstar'],
            write_operations['add_label'],
            write_operations['remove_label'],
        ])

        # Check if filter management is requested
        if kwargs.get('list_filters', False):
            from .gmail_client import GmailClient
            client = GmailClient(config)
            client.connect()

            filters = client.list_filters()
            if not filters:
                click.echo("No filters found")
            else:
                click.echo(f"\nEmail Filters ({len(filters)}):\n")
                for i, f in enumerate(filters, 1):
                    criteria = f.get('criteria', {})
                    action = f.get('action', {})

                    criteria_parts = []
                    if 'from' in criteria:
                        criteria_parts.append(f"from:{criteria['from']}")
                    if 'to' in criteria:
                        criteria_parts.append(f"to:{criteria['to']}")
                    if 'subject' in criteria:
                        criteria_parts.append(f"subject:{criteria['subject']}")
                    if 'query' in criteria:
                        criteria_parts.append(f"query:{criteria['query']}")

                    action_parts = []
                    if action.get('removeLabelIds'):
                        for label in action['removeLabelIds']:
                            if label == 'INBOX':
                                action_parts.append("archive")
                            elif label == 'UNREAD':
                                action_parts.append("mark-read")
                    if action.get('addLabelIds'):
                        for label in action['addLabelIds']:
                            action_parts.append(f"label:{label}")

                    click.echo(f"{i}. [{f.get('id', 'N/A')}]")
                    click.echo(f"   Criteria: {' '.join(criteria_parts) or '(none)'}")
                    click.echo(f"   Action: {', '.join(action_parts) or '(none)'}")
                    click.echo()
            sys.exit(0)

        if kwargs.get('create_filter_from'):
            from .gmail_client import GmailClient
            client = GmailClient(config)
            client.connect()

            from_email = kwargs['create_filter_from']
            label_name = kwargs.get('filter_label')
            no_archive = kwargs.get('filter_no_archive', False)

            if no_archive:
                if not label_name:
                    click.echo("Error: --no-archive requires --filter-label", err=True)
                    sys.exit(1)
                result = client.create_label_only_filter(from_email, label_name)
                if result:
                    click.echo(f"Created label-only filter for '{from_email}'")
                    click.echo(f"  Emails will be labeled '{label_name}' (kept in inbox)")
                else:
                    click.echo(f"Failed to create filter", err=True)
                    sys.exit(1)
            else:
                result = client.create_auto_archive_filter(from_email, label_name)
                if result:
                    click.echo(f"Created auto-archive filter for '{from_email}'")
                    if label_name:
                        click.echo(f"  Emails will be labeled '{label_name}' and archived")
                else:
                    click.echo(f"Failed to create filter", err=True)
                    sys.exit(1)
            sys.exit(0)

        if kwargs.get('delete_filter'):
            from .gmail_client import GmailClient
            client = GmailClient(config)
            client.connect()

            filter_id = kwargs['delete_filter']
            success = client.delete_filter(filter_id)
            if success:
                click.echo(f"Deleted filter {filter_id}")
            else:
                click.echo(f"Failed to delete filter", err=True)
                sys.exit(1)
            sys.exit(0)

        # Check if unsubscribe info is requested
        if kwargs.get('show_unsubscribe_info', False):
            from .gmail_client import GmailClient
            client = GmailClient(config)
            client.connect()

            query = client.build_query()
            max_messages = kwargs.get('max_messages') or 10

            result = client.list_messages(query=query, max_results=max_messages)
            messages = result.get('messages', [])

            if not messages:
                click.echo("No messages found")
                sys.exit(0)

            for msg_info in messages:
                msg_id = msg_info['id']
                parsed = client.get_parsed_message(msg_id)
                unsub_info = client.get_unsubscribe_info(msg_id)

                sender = parsed.get('from', {}).get('email', 'unknown') if parsed else 'unknown'
                subject = (parsed.get('subject', '(no subject)')[:50] if parsed else '(no subject)')

                click.echo(f"\n[{msg_id}] {sender}")
                click.echo(f"  Subject: {subject}")
                if unsub_info:
                    if unsub_info.get('url'):
                        click.echo(f"  Unsubscribe URL: {unsub_info['url']}")
                    if unsub_info.get('mailto'):
                        click.echo(f"  Unsubscribe Email: {unsub_info['mailto']}")
                    if unsub_info.get('one_click'):
                        click.echo(f"  Supports: One-click unsubscribe")
                else:
                    click.echo(f"  No unsubscribe info available")

            sys.exit(0)

        # Check if --show is requested (human-readable email display)
        if kwargs.get('do_show', False):
            from .gmail_client import GmailClient
            from .formatter import OutputFormatter

            # Force include_body for --show
            config.output.include_body = True

            client = GmailClient(config)
            client.connect()
            formatter = OutputFormatter(config)

            query = client.build_query()
            max_messages = kwargs.get('max_messages') or 10

            if not kwargs.get('quiet', False):
                click.echo(f"Fetching messages matching: {query or '(all)'}", err=True)

            result = client.list_messages(query=query, max_results=max_messages)
            messages = result.get('messages', [])

            if not messages:
                click.echo("No messages found")
                sys.exit(0)

            for msg_info in messages:
                msg_id = msg_info['id']
                parsed = client.get_parsed_message(msg_id)
                if parsed:
                    click.echo(formatter.format_readable(parsed))
                    click.echo()  # Add blank line between messages

            sys.exit(0)

        # Check if --download-attachments is requested
        if kwargs.get('attachment_dir'):
            from .gmail_client import GmailClient
            import os

            client = GmailClient(config)
            client.connect()

            query = client.build_query()
            max_messages = kwargs.get('max_messages') or 10
            output_dir = kwargs['attachment_dir']

            if not kwargs.get('quiet', False):
                click.echo(f"Searching for messages with attachments: {query or '(all)'}")

            # Add has:attachment to query if not already there
            if 'has:attachment' not in (query or ''):
                if query:
                    query = f"({query}) has:attachment"
                else:
                    query = "has:attachment"

            result = client.list_messages(query=query, max_results=max_messages)
            messages = result.get('messages', [])

            if not messages:
                click.echo("No messages with attachments found")
                sys.exit(0)

            total_downloaded = 0
            for msg_info in messages:
                msg_id = msg_info['id']
                parsed = client.get_parsed_message(msg_id)
                if parsed:
                    sender = parsed.get('from', {}).get('email', 'unknown')
                    subject = parsed.get('subject', '(no subject)')[:50]

                    downloaded = client.download_all_attachments(msg_id, output_dir)
                    if downloaded:
                        if not kwargs.get('quiet', False):
                            click.echo(f"\n[{sender}] {subject}")
                            for filepath in downloaded:
                                click.echo(f"  → {filepath}")
                        total_downloaded += len(downloaded)

            click.echo(f"\nDownloaded {total_downloaded} attachment(s) to {os.path.abspath(output_dir)}")
            sys.exit(0)

        # Check if unsubscribe is requested
        if kwargs.get('do_unsubscribe', False):
            from .gmail_client import GmailClient
            client = GmailClient(config)
            client.connect()

            query = client.build_query()
            if not query and not kwargs.get('quiet', False):
                click.echo("Warning: No query specified. Use --query, --from, etc. to filter messages.", err=True)
                if not click.confirm("Continue with all messages?"):
                    sys.exit(0)

            max_messages = kwargs.get('max_messages') or 20

            click.echo(f"Searching for messages to unsubscribe from: {query or '(all)'}")
            result = client.list_messages(query=query, max_results=max_messages)
            messages = result.get('messages', [])

            if not messages:
                click.echo("No messages found")
                sys.exit(0)

            # Track unique senders
            seen_senders = set()
            to_unsubscribe = []

            for msg_info in messages:
                msg_id = msg_info['id']
                parsed = client.get_parsed_message(msg_id)
                if not parsed:
                    continue

                sender = parsed.get('from', {}).get('email', '')
                if sender and sender not in seen_senders:
                    unsub_info = client.get_unsubscribe_info(msg_id)
                    if unsub_info:
                        seen_senders.add(sender)
                        to_unsubscribe.append({
                            'message_id': msg_id,
                            'sender': sender,
                            'subject': parsed.get('subject', '(no subject)')[:50]
                        })

            if not to_unsubscribe:
                click.echo("No emails with unsubscribe support found")
                sys.exit(0)

            click.echo(f"\nFound {len(to_unsubscribe)} unique senders to unsubscribe from:")
            for item in to_unsubscribe:
                click.echo(f"  - {item['sender']}: {item['subject']}")

            if kwargs.get('dry_run', False):
                click.echo(f"\n[DRY RUN] Would unsubscribe from {len(to_unsubscribe)} senders")
                sys.exit(0)

            if not click.confirm(f"\nUnsubscribe from all {len(to_unsubscribe)} senders?"):
                click.echo("Cancelled")
                sys.exit(0)

            success_count = 0
            failed_count = 0

            for item in to_unsubscribe:
                click.echo(f"Unsubscribing from {item['sender']}...", nl=False)
                result = client.unsubscribe(item['message_id'])

                if result['success']:
                    click.echo(f" OK ({result['method']})")
                    success_count += 1
                    # Also archive the message
                    if kwargs.get('do_archive', False):
                        client.archive_message(item['message_id'])
                else:
                    click.echo(f" FAILED: {result['message']}")
                    failed_count += 1

            click.echo(f"\nDone: {success_count} succeeded, {failed_count} failed")
            sys.exit(0 if failed_count == 0 else 1)

        # Check if REPL mode is requested
        if kwargs.get('repl', False):
            from .repl import GmailTailREPL
            repl = GmailTailREPL(config)
            repl.run()
        elif has_write_operation:
            # Run batch write operations
            from .gmail_client import GmailClient
            client = GmailClient(config)
            client.connect()

            # Build query
            query = client.build_query()
            if not query and not kwargs.get('quiet', False):
                click.echo("Warning: No query specified. Use --query, --from, --label, etc. to filter messages.", err=True)
                if not click.confirm("Continue with all messages?"):
                    sys.exit(0)

            do_loop = kwargs.get('do_loop', False)
            # Gmail API batchModify limit is 1000 messages
            max_messages = kwargs.get('max_messages') or (1000 if do_loop else 100)
            total_processed = 0
            success = True

            while True:
                # Get matching messages
                if not kwargs.get('quiet', False):
                    click.echo(f"Fetching up to {max_messages} messages matching query: {query or '(all)'}")

                all_message_ids = []
                page_token = None

                while len(all_message_ids) < max_messages:
                    result = client.list_messages(
                        query=query,
                        page_token=page_token,
                        max_results=min(100, max_messages - len(all_message_ids))
                    )

                    messages = result.get('messages', [])
                    if not messages:
                        break

                    all_message_ids.extend([m['id'] for m in messages])
                    page_token = result.get('nextPageToken')

                    if not page_token:
                        break

                if not all_message_ids:
                    if total_processed == 0:
                        if not kwargs.get('quiet', False):
                            click.echo("No messages found matching the query.")
                    else:
                        if not kwargs.get('quiet', False):
                            click.echo(f"Done. Total messages processed: {total_processed}")
                    break

                if not kwargs.get('quiet', False):
                    click.echo(f"Found {len(all_message_ids)} messages.")

                # Dry run mode
                if kwargs.get('dry_run', False):
                    click.echo(f"[DRY RUN] Would perform operations on {len(all_message_ids)} messages")
                    break

                # Perform write operations
                if write_operations['archive']:
                    if not kwargs.get('quiet', False):
                        click.echo(f"Archiving {len(all_message_ids)} messages...")
                    success = client.batch_archive(all_message_ids) and success
                    if success and not kwargs.get('quiet', False):
                        click.echo(f"Archived {len(all_message_ids)} messages.")

                if write_operations['mark_read']:
                    if not kwargs.get('quiet', False):
                        click.echo(f"Marking {len(all_message_ids)} messages as read...")
                    success = client.batch_mark_as_read(all_message_ids) and success
                    if success and not kwargs.get('quiet', False):
                        click.echo(f"Marked {len(all_message_ids)} messages as read.")

                if write_operations['mark_unread']:
                    if not kwargs.get('quiet', False):
                        click.echo(f"Marking {len(all_message_ids)} messages as unread...")
                    success = client.batch_modify(all_message_ids, add_labels=['UNREAD']) and success
                    if success and not kwargs.get('quiet', False):
                        click.echo(f"Marked {len(all_message_ids)} messages as unread.")

                if write_operations['trash']:
                    if not kwargs.get('quiet', False):
                        click.echo(f"Moving {len(all_message_ids)} messages to trash...")
                    # Trash doesn't have batch API, do individually
                    for msg_id in all_message_ids:
                        client.trash_message(msg_id)
                    if not kwargs.get('quiet', False):
                        click.echo(f"Moved {len(all_message_ids)} messages to trash.")

                if write_operations['star']:
                    if not kwargs.get('quiet', False):
                        click.echo(f"Starring {len(all_message_ids)} messages...")
                    success = client.batch_modify(all_message_ids, add_labels=['STARRED']) and success
                    if success and not kwargs.get('quiet', False):
                        click.echo(f"Starred {len(all_message_ids)} messages.")

                if write_operations['unstar']:
                    if not kwargs.get('quiet', False):
                        click.echo(f"Unstarring {len(all_message_ids)} messages...")
                    success = client.batch_modify(all_message_ids, remove_labels=['STARRED']) and success
                    if success and not kwargs.get('quiet', False):
                        click.echo(f"Unstarred {len(all_message_ids)} messages.")

                if write_operations['add_label']:
                    label_name = write_operations['add_label']
                    if not kwargs.get('quiet', False):
                        click.echo(f"Adding label '{label_name}' to {len(all_message_ids)} messages...")
                    label_id = client.get_or_create_label(label_name)
                    if label_id:
                        success = client.batch_modify(all_message_ids, add_labels=[label_id]) and success
                        if success and not kwargs.get('quiet', False):
                            click.echo(f"Added label '{label_name}' to {len(all_message_ids)} messages.")
                    else:
                        click.echo(f"Error: Could not find or create label '{label_name}'", err=True)
                        success = False

                if write_operations['remove_label']:
                    label_name = write_operations['remove_label']
                    if not kwargs.get('quiet', False):
                        click.echo(f"Removing label '{label_name}' from {len(all_message_ids)} messages...")
                    label = client.find_label_by_name(label_name)
                    if label:
                        success = client.batch_modify(all_message_ids, remove_labels=[label['id']]) and success
                        if success and not kwargs.get('quiet', False):
                            click.echo(f"Removed label '{label_name}' from {len(all_message_ids)} messages.")
                    else:
                        click.echo(f"Error: Label '{label_name}' not found", err=True)
                        success = False

                total_processed += len(all_message_ids)

                # If not looping, break after first batch
                if not do_loop:
                    break

                # If we got fewer messages than requested, we're done
                if len(all_message_ids) < max_messages:
                    if not kwargs.get('quiet', False):
                        click.echo(f"Done. Total messages processed: {total_processed}")
                    break

            sys.exit(0 if success else 1)

        else:
            # Initialize and run gmailtail (read-only mode)
            gmailtail = GmailTail(config)
            gmailtail.run()

    except KeyboardInterrupt:
        if not kwargs.get('quiet', False):
            click.echo("\nStopped by user", err=True)
        sys.exit(0)
    except Exception as e:
        if not kwargs.get('quiet', False):
            click.echo(f"Error: {e}", err=True)
        sys.exit(1)


if __name__ == '__main__':
    main()