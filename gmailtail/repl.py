"""
Interactive REPL mode for gmailtail
"""

import cmd
import shlex
import sys
from typing import List, Optional, Dict, Any

from .config import Config
from .gmail_client import GmailClient
from .formatter import OutputFormatter
from .checkpoint import Checkpoint


class GmailTailREPL(cmd.Cmd):
    """Interactive REPL for gmailtail"""
    
    intro = "Welcome to gmailtail REPL mode. Type 'help' for commands."
    
    def __init__(self, config: Config):
        super().__init__()
        self.config = config
        self.client = GmailClient(config)
        self.formatter = OutputFormatter(config)
        self.checkpoint = None
        self.current_label = "INBOX"
        
        # Override output format for REPL to be human-readable
        self.config.output.format = 'compact'
        
        # Set initial prompt
        self.prompt = f"gmailtail({self.current_label})> "
        
    def run(self):
        """Start the REPL"""
        try:
            # Ensure directories exist
            self.config.ensure_directories()
            
            # Connect to Gmail
            print("Connecting to Gmail API...")
            self.client.connect()
            print("Connected successfully")
            
            # Initialize checkpoint
            self.checkpoint = Checkpoint(self.config)
            
            # Start command loop
            self.cmdloop()
            
        except KeyboardInterrupt:
            print("\nGoodbye!")
            sys.exit(0)
        except Exception as e:
            print(f"Error: {e}")
            sys.exit(1)
    
    def do_query(self, args: str):
        """Execute a Gmail query
        Usage: query <query-string>
        Example: query from:noreply@github.com subject:alert
        """
        if not args.strip():
            print("Error: Query string is required")
            return
        
        try:
            # Execute query
            result = self.client.list_messages(
                query=args.strip(),
                max_results=self.config.monitoring.batch_size
            )
            
            messages = result.get('messages', [])
            if messages:
                print(f"\n=== Found {len(messages)} messages ===")
                print()
                
                # Process and display messages
                for i, message_info in enumerate(messages, 1):
                    parsed_message = self.client.get_parsed_message(message_info['id'])
                    if parsed_message:
                        print(f"{i:2d}. [{message_info['id']}] ", end="")
                        self.formatter.output_message(parsed_message)
                print()
            else:
                print("No messages found for this query")
                    
        except Exception as e:
            print(f"Error executing query: {e}")
    
    def do_tail(self, args: str):
        """Tail emails from a mailbox or label
        Usage: tail [mailbox/label] [num_of_emails]
        Example: tail INBOX 10
        Example: tail important 5
        """
        parts = shlex.split(args) if args else []
        
        # Parse arguments
        label = self.current_label
        num_emails = 10
        
        if len(parts) >= 1:
            label = parts[0]
        if len(parts) >= 2:
            try:
                num_emails = int(parts[1])
            except ValueError:
                print("Error: Number of emails must be an integer")
                return
        
        try:
            # Build query for the label
            query = f"in:{label}"
            
            # Get messages
            result = self.client.list_messages(
                query=query,
                max_results=num_emails
            )
            
            messages = result.get('messages', [])
            if messages:
                print(f"\n=== Showing {len(messages)} recent emails from {label} ===")
                print()
                
                # Process and display messages
                for i, message_info in enumerate(messages, 1):
                    parsed_message = self.client.get_parsed_message(message_info['id'])
                    if parsed_message:
                        print(f"{i:2d}. [{message_info['id']}] ", end="")
                        self.formatter.output_message(parsed_message)
                print()
            else:
                print(f"No emails found in {label}")
                    
        except Exception as e:
            print(f"Error tailing {label}: {e}")
    
    def do_ls(self, args: str):
        """List emails from current or specified label
        
        Usage: 
            ls [--unread|-u] [LABEL] [LIMIT]
            
        Arguments:
            LABEL   Label/mailbox name (default: current label)
            LIMIT   Number of emails to show (default: 10)
            
        Options:
            --unread, -u    Show only unread emails
            
        Examples:
            ls                    # Show 10 emails from current label
            ls 20                 # Show 20 emails from current label  
            ls INBOX              # Show 10 emails from INBOX
            ls INBOX 20           # Show 20 emails from INBOX
            ls --unread           # Show unread emails from current label
            ls --unread INBOX 20  # Show 20 unread emails from INBOX
            
        Note: For numeric label names, use quotes: ls "123"
        """
        parts = shlex.split(args) if args else []
        
        # Parse options first
        unread_mode = False
        filtered_parts = []
        
        i = 0
        while i < len(parts):
            if parts[i] in ['--unread', '-u']:
                unread_mode = True
            elif parts[i] == 'unread':  # Keep backward compatibility
                unread_mode = True
            else:
                filtered_parts.append(parts[i])
            i += 1
        
        # Parse remaining arguments: [label] [limit]
        label = self.current_label
        limit = 10
        
        # Parse arguments based on their types and positions
        if len(filtered_parts) == 1:
            arg = filtered_parts[0]
            if arg.isdigit():
                # Single numeric argument - treat as limit
                limit = int(arg)
            else:
                # Single non-numeric argument - treat as label
                label = arg
        elif len(filtered_parts) == 2:
            # Two arguments - determine which is label and which is limit
            first, second = filtered_parts[0], filtered_parts[1]
            
            if first.isdigit() and second.isdigit():
                # Both are numeric - this is ambiguous, treat first as limit
                print("Warning: Both arguments are numeric. Treating first as limit, second as label.")
                limit = int(first)
                label = second
            elif first.isdigit() and not second.isdigit():
                # First is numeric, second is not - first is limit, second is label
                limit = int(first)
                label = second
            elif not first.isdigit() and second.isdigit():
                # First is not numeric, second is - first is label, second is limit
                label = first
                limit = int(second)
            else:
                # Neither is numeric - first is label, second is invalid
                label = first
                print(f"Warning: Ignoring non-numeric limit argument: {second}")
        elif len(filtered_parts) > 2:
            print("Error: Too many arguments. Usage: ls [--unread] [label] [limit]")
            return
        
        # Execute the appropriate command
        if unread_mode:
            # Call unread command with proper arguments
            unread_args = []
            if label != self.current_label:
                unread_args.append(label)
            if limit != self.config.monitoring.batch_size:
                unread_args.append(str(limit))
            return self.do_unread(' '.join(unread_args))
        else:
            # Call tail command with proper arguments  
            tail_args = []
            if label != self.current_label:
                tail_args.append(label)
            if limit != 10:
                tail_args.append(str(limit))
            return self.do_tail(' '.join(tail_args))
    
    def do_unread(self, args: str):
        """Show unread emails from a label
        Usage: unread [label] [limit]
        Example: unread
        Example: unread important
        Example: unread INBOX 5
        """
        parts = shlex.split(args) if args else []
        
        # Parse arguments
        label = self.current_label
        limit = self.config.monitoring.batch_size
        
        if len(parts) >= 1:
            # If first argument is a number, treat it as limit for current label
            try:
                limit = int(parts[0])
            except ValueError:
                # If not a number, treat as label name
                label = parts[0]
        if len(parts) >= 2:
            try:
                limit = int(parts[1])
            except ValueError:
                print("Error: Limit must be an integer")
                return
        
        try:
            # Build query for unread emails in the label
            query = f"in:{label} is:unread"
            
            # Get messages
            result = self.client.list_messages(
                query=query,
                max_results=limit
            )
            
            messages = result.get('messages', [])
            if messages:
                print(f"\n=== Found {len(messages)} unread emails in {label} ===")
                print()
                
                # Process and display messages
                for i, message_info in enumerate(messages, 1):
                    parsed_message = self.client.get_parsed_message(message_info['id'])
                    if parsed_message:
                        print(f"{i:2d}. [{message_info['id']}] ", end="")
                        self.formatter.output_message(parsed_message)
                print()
            else:
                print(f"No unread emails found in {label}")
                    
        except Exception as e:
            print(f"Error getting unread emails from {label}: {e}")
    
    def do_labels(self, args: str):
        """List all available labels
        Usage: labels
        """
        try:
            labels = self.client.service.users().labels().list(userId='me').execute()
            
            print("Available labels:")
            for label in labels.get('labels', []):
                label_name = label['name']
                label_id = label['id']
                print(f"  {label_name} ({label_id})")
                
        except Exception as e:
            print(f"Error getting labels: {e}")
    
    def do_profile(self, args: str):
        """Show Gmail profile information
        Usage: profile
        """
        try:
            profile = self.client.get_profile()
            if profile:
                print(f"Email: {profile.get('emailAddress', 'N/A')}")
                print(f"Messages Total: {profile.get('messagesTotal', 'N/A')}")
                print(f"Threads Total: {profile.get('threadsTotal', 'N/A')}")
                print(f"History ID: {profile.get('historyId', 'N/A')}")
            else:
                print("Could not retrieve profile information")
                
        except Exception as e:
            print(f"Error getting profile: {e}")
    
    def do_read(self, args: str):
        """Read a specific email by ID
        Usage: read <message-id> [without-body]
        Example: read 18c5b2a4f2e1d8f0
        Example: read 18c5b2a4f2e1d8f0 without-body
        """
        if not args.strip():
            print("Error: Message ID is required")
            return
        
        parts = shlex.split(args)
        message_id = parts[0]
        without_body = len(parts) > 1 and parts[1] == "without-body"
        
        try:
            # Always enable body and attachments for detailed view in REPL
            original_include_body = self.config.output.include_body
            original_include_attachments = self.config.output.include_attachments
            original_max_body_length = self.config.output.max_body_length
            self.config.output.include_body = True
            self.config.output.include_attachments = True
            # Set very high limit to avoid truncation in read command
            self.config.output.max_body_length = 10000000  # 10MB limit
            
            # Get the parsed message
            parsed_message = self.client.get_parsed_message(message_id)
            
            # Restore original settings
            self.config.output.include_body = original_include_body
            self.config.output.include_attachments = original_include_attachments
            self.config.output.max_body_length = original_max_body_length
            
            if not parsed_message:
                print(f"Message with ID '{message_id}' not found")
                return
            
            # Display the full message with more details
            print(f"\n=== Email Details ===")
            print(f"ID: {parsed_message.get('id', 'N/A')}")
            print(f"Subject: {parsed_message.get('subject', 'No subject')}")
            print(f"From: {self._format_email_address(parsed_message.get('from', {}))}")
            
            # Display recipients
            to_addresses = parsed_message.get('to', [])
            if to_addresses:
                print(f"To: {', '.join([self._format_email_address(addr) for addr in to_addresses])}")
            
            cc_addresses = parsed_message.get('cc', [])
            if cc_addresses:
                print(f"CC: {', '.join([self._format_email_address(addr) for addr in cc_addresses])}")
            
            print(f"Date: {parsed_message.get('date', 'N/A')}")
            print(f"Labels: {', '.join(parsed_message.get('labels', []))}")
            
            # Display attachments if any
            attachments = parsed_message.get('attachments', [])
            if attachments:
                print(f"Attachments: {len(attachments)} file(s)")
                for attachment in attachments:
                    filename = attachment.get('filename', 'Unknown')
                    size = attachment.get('size', 0)
                    print(f"  - {filename} ({size} bytes)")
            
            # Display snippet
            snippet = parsed_message.get('snippet', '')
            if snippet:
                print(f"\nSnippet: {snippet}")
            
            # Display body if available and not in without-body mode
            if not without_body:
                body = parsed_message.get('body', '')
                if body:
                    # Check if body contains HTML and convert to readable text
                    readable_body = self._convert_html_to_text(body)
                    print(f"\n=== Body ===")
                    print(readable_body)
                elif not snippet:
                    print("\nNo body content available")
                
        except Exception as e:
            print(f"Error reading message {message_id}: {e}")
    
    def _convert_html_to_text(self, body: str) -> str:
        """Convert HTML body to human-readable text for REPL display"""
        # Check if the body contains HTML tags
        if '<' in body and '>' in body:
            try:
                import html2text
                h = html2text.HTML2Text()
                h.ignore_links = False
                h.ignore_images = False
                h.ignore_emphasis = False
                h.body_width = 80  # Set reasonable width for terminal
                h.unicode_snob = True
                h.skip_internal_links = True
                return h.handle(body)
            except ImportError:
                # Fallback to basic HTML stripping if html2text is not available
                import html
                import re
                return html.unescape(re.sub(r'<[^>]+>', '', body))
        else:
            # Plain text, return as-is
            return body
    
    def _format_email_address(self, addr):
        """Format email address for display"""
        if isinstance(addr, dict):
            name = addr.get('name', '')
            email = addr.get('email', '')
            if name:
                return f"{name} <{email}>"
            else:
                return email
        return str(addr)
    
    def do_use(self, args: str):
        """Switch current label
        Usage: use <label>
        Example: use INBOX
        Example: use important
        """
        if not args.strip():
            print("Error: Label name is required")
            return
        
        label = args.strip()
        self.current_label = label
        self.prompt = f"gmailtail({self.current_label})> "
        print(f"Switched to label: {label}")
    
    def do_config(self, args: str):
        """Show current configuration
        Usage: config
        """
        print("Current configuration:")
        print(f"  Current label: {self.current_label}")
        print(f"  Batch size: {self.config.monitoring.batch_size}")
        print(f"  Poll interval: {self.config.monitoring.poll_interval}")
        print(f"  Output format: {self.config.output.format}")
        print(f"  Include body: {self.config.output.include_body}")
        print(f"  Include attachments: {self.config.output.include_attachments}")

        if self.config.filters.query:
            print(f"  Query filter: {self.config.filters.query}")
        if self.config.filters.from_email:
            print(f"  From filter: {self.config.filters.from_email}")
        if self.config.filters.to:
            print(f"  To filter: {self.config.filters.to}")
        if self.config.filters.subject:
            print(f"  Subject filter: {self.config.filters.subject}")
        if self.config.filters.labels:
            print(f"  Label filters: {', '.join(self.config.filters.labels)}")

    # =========================================================================
    # Write Operations
    # =========================================================================

    def _parse_message_ids(self, args: str) -> List[str]:
        """Parse message IDs from arguments. Supports single ID, multiple IDs, or ranges like 1-5."""
        if not args.strip():
            return []

        parts = shlex.split(args)
        message_ids = []

        for part in parts:
            # Check for range syntax (e.g., "1-5" referring to last listed messages)
            if '-' in part and part.replace('-', '').isdigit():
                # This would require storing last listed messages - skip for now
                message_ids.append(part)
            else:
                message_ids.append(part)

        return message_ids

    def do_archive(self, args: str):
        """Archive message(s) - remove from INBOX
        Usage: archive <message-id> [message-id2 ...]
        Example: archive 18c5b2a4f2e1d8f0
        Example: archive 18c5b2a4f2e1d8f0 18c5b2a4f2e1d8f1
        """
        message_ids = self._parse_message_ids(args)
        if not message_ids:
            print("Error: At least one message ID is required")
            return

        try:
            if len(message_ids) == 1:
                success = self.client.archive_message(message_ids[0])
                if success:
                    print(f"Archived message {message_ids[0]}")
                else:
                    print(f"Failed to archive message {message_ids[0]}")
            else:
                success = self.client.batch_archive(message_ids)
                if success:
                    print(f"Archived {len(message_ids)} messages")
                else:
                    print(f"Failed to archive messages")

        except Exception as e:
            print(f"Error archiving message(s): {e}")

    def do_unarchive(self, args: str):
        """Unarchive message(s) - move back to INBOX
        Usage: unarchive <message-id> [message-id2 ...]
        Example: unarchive 18c5b2a4f2e1d8f0
        """
        message_ids = self._parse_message_ids(args)
        if not message_ids:
            print("Error: At least one message ID is required")
            return

        try:
            if len(message_ids) == 1:
                success = self.client.unarchive_message(message_ids[0])
                if success:
                    print(f"Moved message {message_ids[0]} back to INBOX")
                else:
                    print(f"Failed to unarchive message {message_ids[0]}")
            else:
                success = self.client.batch_modify(message_ids, add_labels=['INBOX'])
                if success:
                    print(f"Moved {len(message_ids)} messages back to INBOX")
                else:
                    print(f"Failed to unarchive messages")

        except Exception as e:
            print(f"Error unarchiving message(s): {e}")

    def do_markread(self, args: str):
        """Mark message(s) as read
        Usage: markread <message-id> [message-id2 ...]
        Example: markread 18c5b2a4f2e1d8f0
        """
        message_ids = self._parse_message_ids(args)
        if not message_ids:
            print("Error: At least one message ID is required")
            return

        try:
            if len(message_ids) == 1:
                success = self.client.mark_as_read(message_ids[0])
                if success:
                    print(f"Marked message {message_ids[0]} as read")
                else:
                    print(f"Failed to mark message {message_ids[0]} as read")
            else:
                success = self.client.batch_mark_as_read(message_ids)
                if success:
                    print(f"Marked {len(message_ids)} messages as read")
                else:
                    print(f"Failed to mark messages as read")

        except Exception as e:
            print(f"Error marking message(s) as read: {e}")

    def do_markunread(self, args: str):
        """Mark message(s) as unread
        Usage: markunread <message-id> [message-id2 ...]
        Example: markunread 18c5b2a4f2e1d8f0
        """
        message_ids = self._parse_message_ids(args)
        if not message_ids:
            print("Error: At least one message ID is required")
            return

        try:
            if len(message_ids) == 1:
                success = self.client.mark_as_unread(message_ids[0])
                if success:
                    print(f"Marked message {message_ids[0]} as unread")
                else:
                    print(f"Failed to mark message {message_ids[0]} as unread")
            else:
                success = self.client.batch_modify(message_ids, add_labels=['UNREAD'])
                if success:
                    print(f"Marked {len(message_ids)} messages as unread")
                else:
                    print(f"Failed to mark messages as unread")

        except Exception as e:
            print(f"Error marking message(s) as unread: {e}")

    def do_star(self, args: str):
        """Star message(s)
        Usage: star <message-id> [message-id2 ...]
        Example: star 18c5b2a4f2e1d8f0
        """
        message_ids = self._parse_message_ids(args)
        if not message_ids:
            print("Error: At least one message ID is required")
            return

        try:
            if len(message_ids) == 1:
                success = self.client.star_message(message_ids[0])
                if success:
                    print(f"Starred message {message_ids[0]}")
                else:
                    print(f"Failed to star message {message_ids[0]}")
            else:
                success = self.client.batch_modify(message_ids, add_labels=['STARRED'])
                if success:
                    print(f"Starred {len(message_ids)} messages")
                else:
                    print(f"Failed to star messages")

        except Exception as e:
            print(f"Error starring message(s): {e}")

    def do_unstar(self, args: str):
        """Unstar message(s)
        Usage: unstar <message-id> [message-id2 ...]
        Example: unstar 18c5b2a4f2e1d8f0
        """
        message_ids = self._parse_message_ids(args)
        if not message_ids:
            print("Error: At least one message ID is required")
            return

        try:
            if len(message_ids) == 1:
                success = self.client.unstar_message(message_ids[0])
                if success:
                    print(f"Unstarred message {message_ids[0]}")
                else:
                    print(f"Failed to unstar message {message_ids[0]}")
            else:
                success = self.client.batch_modify(message_ids, remove_labels=['STARRED'])
                if success:
                    print(f"Unstarred {len(message_ids)} messages")
                else:
                    print(f"Failed to unstar messages")

        except Exception as e:
            print(f"Error unstarring message(s): {e}")

    def do_trash(self, args: str):
        """Move message(s) to trash
        Usage: trash <message-id> [message-id2 ...]
        Example: trash 18c5b2a4f2e1d8f0
        """
        message_ids = self._parse_message_ids(args)
        if not message_ids:
            print("Error: At least one message ID is required")
            return

        try:
            success_count = 0
            for msg_id in message_ids:
                if self.client.trash_message(msg_id):
                    success_count += 1

            if success_count == len(message_ids):
                print(f"Moved {success_count} message(s) to trash")
            else:
                print(f"Moved {success_count}/{len(message_ids)} message(s) to trash")

        except Exception as e:
            print(f"Error trashing message(s): {e}")

    def do_untrash(self, args: str):
        """Remove message(s) from trash
        Usage: untrash <message-id> [message-id2 ...]
        Example: untrash 18c5b2a4f2e1d8f0
        """
        message_ids = self._parse_message_ids(args)
        if not message_ids:
            print("Error: At least one message ID is required")
            return

        try:
            success_count = 0
            for msg_id in message_ids:
                if self.client.untrash_message(msg_id):
                    success_count += 1

            if success_count == len(message_ids):
                print(f"Restored {success_count} message(s) from trash")
            else:
                print(f"Restored {success_count}/{len(message_ids)} message(s) from trash")

        except Exception as e:
            print(f"Error restoring message(s) from trash: {e}")

    def do_delete(self, args: str):
        """Permanently delete message(s) - CANNOT BE UNDONE!
        Usage: delete <message-id> [message-id2 ...]
        Example: delete 18c5b2a4f2e1d8f0
        """
        message_ids = self._parse_message_ids(args)
        if not message_ids:
            print("Error: At least one message ID is required")
            return

        # Confirm deletion
        print(f"WARNING: This will PERMANENTLY delete {len(message_ids)} message(s).")
        print("This action cannot be undone!")
        confirm = input("Type 'yes' to confirm: ")

        if confirm.lower() != 'yes':
            print("Deletion cancelled")
            return

        try:
            success_count = 0
            for msg_id in message_ids:
                if self.client.delete_message(msg_id):
                    success_count += 1

            if success_count == len(message_ids):
                print(f"Permanently deleted {success_count} message(s)")
            else:
                print(f"Deleted {success_count}/{len(message_ids)} message(s)")

        except Exception as e:
            print(f"Error deleting message(s): {e}")

    def do_label(self, args: str):
        """Add a label to message(s)
        Usage: label <message-id> <label-name>
        Example: label 18c5b2a4f2e1d8f0 important
        Example: label 18c5b2a4f2e1d8f0 "My Custom Label"
        """
        parts = shlex.split(args) if args else []
        if len(parts) < 2:
            print("Error: Message ID and label name are required")
            print("Usage: label <message-id> <label-name>")
            return

        message_id = parts[0]
        label_name = parts[1]

        try:
            # Find or create the label
            label_id = self.client.get_or_create_label(label_name)
            if not label_id:
                print(f"Error: Could not find or create label '{label_name}'")
                return

            success = self.client.add_label(message_id, label_id)
            if success:
                print(f"Added label '{label_name}' to message {message_id}")
            else:
                print(f"Failed to add label to message {message_id}")

        except Exception as e:
            print(f"Error adding label: {e}")

    def do_unlabel(self, args: str):
        """Remove a label from message(s)
        Usage: unlabel <message-id> <label-name>
        Example: unlabel 18c5b2a4f2e1d8f0 important
        """
        parts = shlex.split(args) if args else []
        if len(parts) < 2:
            print("Error: Message ID and label name are required")
            print("Usage: unlabel <message-id> <label-name>")
            return

        message_id = parts[0]
        label_name = parts[1]

        try:
            # Find the label
            label = self.client.find_label_by_name(label_name)
            if not label:
                print(f"Error: Label '{label_name}' not found")
                return

            success = self.client.remove_label(message_id, label['id'])
            if success:
                print(f"Removed label '{label_name}' from message {message_id}")
            else:
                print(f"Failed to remove label from message {message_id}")

        except Exception as e:
            print(f"Error removing label: {e}")

    def do_mklabel(self, args: str):
        """Create a new label
        Usage: mklabel <label-name>
        Example: mklabel "My New Label"
        """
        if not args.strip():
            print("Error: Label name is required")
            return

        label_name = args.strip().strip('"').strip("'")

        try:
            label = self.client.create_label(label_name)
            if label:
                print(f"Created label '{label_name}' (ID: {label['id']})")
            else:
                print(f"Failed to create label '{label_name}'")

        except Exception as e:
            print(f"Error creating label: {e}")

    def do_rmlabel(self, args: str):
        """Delete a label (cannot delete system labels)
        Usage: rmlabel <label-name>
        Example: rmlabel "My Old Label"
        """
        if not args.strip():
            print("Error: Label name is required")
            return

        label_name = args.strip().strip('"').strip("'")

        try:
            # Find the label
            label = self.client.find_label_by_name(label_name)
            if not label:
                print(f"Error: Label '{label_name}' not found")
                return

            # Check if it's a system label
            if label.get('type') == 'system':
                print(f"Error: Cannot delete system label '{label_name}'")
                return

            # Confirm deletion
            confirm = input(f"Delete label '{label_name}'? (yes/no): ")
            if confirm.lower() != 'yes':
                print("Cancelled")
                return

            success = self.client.delete_label(label['id'])
            if success:
                print(f"Deleted label '{label_name}'")
            else:
                print(f"Failed to delete label '{label_name}'")

        except Exception as e:
            print(f"Error deleting label: {e}")

    def do_important(self, args: str):
        """Mark message(s) as important
        Usage: important <message-id> [message-id2 ...]
        Example: important 18c5b2a4f2e1d8f0
        """
        message_ids = self._parse_message_ids(args)
        if not message_ids:
            print("Error: At least one message ID is required")
            return

        try:
            if len(message_ids) == 1:
                success = self.client.mark_important(message_ids[0])
                if success:
                    print(f"Marked message {message_ids[0]} as important")
                else:
                    print(f"Failed to mark message {message_ids[0]} as important")
            else:
                success = self.client.batch_modify(message_ids, add_labels=['IMPORTANT'])
                if success:
                    print(f"Marked {len(message_ids)} messages as important")
                else:
                    print(f"Failed to mark messages as important")

        except Exception as e:
            print(f"Error marking message(s) as important: {e}")

    def do_unimportant(self, args: str):
        """Mark message(s) as not important
        Usage: unimportant <message-id> [message-id2 ...]
        Example: unimportant 18c5b2a4f2e1d8f0
        """
        message_ids = self._parse_message_ids(args)
        if not message_ids:
            print("Error: At least one message ID is required")
            return

        try:
            if len(message_ids) == 1:
                success = self.client.mark_not_important(message_ids[0])
                if success:
                    print(f"Marked message {message_ids[0]} as not important")
                else:
                    print(f"Failed to mark message {message_ids[0]} as not important")
            else:
                success = self.client.batch_modify(message_ids, remove_labels=['IMPORTANT'])
                if success:
                    print(f"Marked {len(message_ids)} messages as not important")
                else:
                    print(f"Failed to mark messages as not important")

        except Exception as e:
            print(f"Error marking message(s) as not important: {e}")

    # =========================================================================
    # Filter Management
    # =========================================================================

    def do_filters(self, args: str):
        """List all email filters
        Usage: filters
        """
        try:
            filters = self.client.list_filters()

            if not filters:
                print("No filters found")
                return

            print(f"\n=== Email Filters ({len(filters)}) ===\n")

            for i, f in enumerate(filters, 1):
                filter_id = f.get('id', 'N/A')
                criteria = f.get('criteria', {})
                action = f.get('action', {})

                # Format criteria
                criteria_parts = []
                if 'from' in criteria:
                    criteria_parts.append(f"from:{criteria['from']}")
                if 'to' in criteria:
                    criteria_parts.append(f"to:{criteria['to']}")
                if 'subject' in criteria:
                    criteria_parts.append(f"subject:{criteria['subject']}")
                if 'query' in criteria:
                    criteria_parts.append(f"query:{criteria['query']}")
                if criteria.get('hasAttachment'):
                    criteria_parts.append("has:attachment")

                # Format actions
                action_parts = []
                if action.get('removeLabelIds'):
                    for label in action['removeLabelIds']:
                        if label == 'INBOX':
                            action_parts.append("archive")
                        elif label == 'UNREAD':
                            action_parts.append("mark-read")
                        else:
                            action_parts.append(f"remove:{label}")
                if action.get('addLabelIds'):
                    for label in action['addLabelIds']:
                        action_parts.append(f"label:{label}")
                if action.get('forward'):
                    action_parts.append(f"forward:{action['forward']}")

                criteria_str = ' '.join(criteria_parts) if criteria_parts else '(no criteria)'
                action_str = ', '.join(action_parts) if action_parts else '(no action)'

                print(f"{i}. [{filter_id}]")
                print(f"   Criteria: {criteria_str}")
                print(f"   Action: {action_str}")
                print()

        except Exception as e:
            print(f"Error listing filters: {e}")

    def do_mkfilter(self, args: str):
        """Create a new email filter
        Usage: mkfilter <from|to|subject|query>=<value> [action]

        Actions:
            --archive         Skip inbox (auto-archive)
            --mark-read       Mark as read
            --label <name>    Apply label
            --delete          Move to trash
            --star            Star the message
            --important       Mark as important

        Examples:
            mkfilter from=newsletter@example.com --archive
            mkfilter from=@marketing.com --archive --label Marketing
            mkfilter subject="Weekly Report" --label Reports
            mkfilter query="is:unread from:bot@" --archive --mark-read
        """
        if not args.strip():
            print("Error: Filter criteria required")
            print("Usage: mkfilter from=<email> [--archive] [--label <name>]")
            return

        parts = shlex.split(args)

        # Parse criteria and actions
        criteria = {}
        action = {}

        i = 0
        while i < len(parts):
            part = parts[i]

            if '=' in part and not part.startswith('--'):
                key, value = part.split('=', 1)
                key = key.lower()
                if key in ['from', 'to', 'subject', 'query']:
                    criteria[key] = value
                else:
                    print(f"Warning: Unknown criteria '{key}'")

            elif part == '--archive':
                action.setdefault('removeLabelIds', []).append('INBOX')

            elif part == '--mark-read':
                action.setdefault('removeLabelIds', []).append('UNREAD')

            elif part == '--label':
                if i + 1 < len(parts):
                    i += 1
                    label_name = parts[i]
                    label_id = self.client.get_or_create_label(label_name)
                    if label_id:
                        action.setdefault('addLabelIds', []).append(label_id)
                    else:
                        print(f"Error: Could not find or create label '{label_name}'")
                        return
                else:
                    print("Error: --label requires a label name")
                    return

            elif part == '--delete':
                action.setdefault('addLabelIds', []).append('TRASH')

            elif part == '--star':
                action.setdefault('addLabelIds', []).append('STARRED')

            elif part == '--important':
                action.setdefault('addLabelIds', []).append('IMPORTANT')

            i += 1

        if not criteria:
            print("Error: At least one criteria (from, to, subject, query) is required")
            return

        if not action:
            print("Error: At least one action (--archive, --label, etc.) is required")
            return

        try:
            result = self.client.create_filter(criteria, action)
            if result:
                print(f"Created filter (ID: {result['id']})")
                print(f"  Criteria: {criteria}")
                print(f"  Action: {action}")
            else:
                print("Failed to create filter")

        except Exception as e:
            print(f"Error creating filter: {e}")

    def do_rmfilter(self, args: str):
        """Delete an email filter
        Usage: rmfilter <filter-id>
        Example: rmfilter ANe1Bmj8Q8zOjX...

        Tip: Use 'filters' command to see filter IDs
        """
        if not args.strip():
            print("Error: Filter ID is required")
            print("Use 'filters' command to see filter IDs")
            return

        filter_id = args.strip()

        try:
            # Get filter details first
            filter_info = self.client.get_filter(filter_id)
            if not filter_info:
                print(f"Filter '{filter_id}' not found")
                return

            # Confirm deletion
            criteria = filter_info.get('criteria', {})
            print(f"Filter criteria: {criteria}")
            confirm = input("Delete this filter? (yes/no): ")

            if confirm.lower() != 'yes':
                print("Cancelled")
                return

            success = self.client.delete_filter(filter_id)
            if success:
                print(f"Deleted filter {filter_id}")
            else:
                print(f"Failed to delete filter")

        except Exception as e:
            print(f"Error deleting filter: {e}")

    def do_autoarchive(self, args: str):
        """Create an auto-archive filter for a sender (convenience command)
        Usage: autoarchive <sender-email-or-domain> [label-name]

        Examples:
            autoarchive newsletter@example.com
            autoarchive @marketing.com Marketing
            autoarchive notifications@github.com GitHub
        """
        parts = shlex.split(args) if args else []

        if not parts:
            print("Error: Sender email or domain is required")
            print("Example: autoarchive newsletter@example.com")
            return

        from_email = parts[0]
        label_name = parts[1] if len(parts) > 1 else None

        try:
            result = self.client.create_auto_archive_filter(from_email, label_name)
            if result:
                print(f"Created auto-archive filter for '{from_email}'")
                if label_name:
                    print(f"  Emails will be labeled '{label_name}' and archived")
                else:
                    print(f"  Emails will be automatically archived")
            else:
                print("Failed to create filter")

        except Exception as e:
            print(f"Error creating auto-archive filter: {e}")

    # =========================================================================
    # Unsubscribe
    # =========================================================================

    def do_unsubinfo(self, args: str):
        """Show unsubscribe information for an email
        Usage: unsubinfo <message-id>
        Example: unsubinfo 18c5b2a4f2e1d8f0
        """
        if not args.strip():
            print("Error: Message ID is required")
            return

        message_id = args.strip()

        try:
            info = self.client.get_unsubscribe_info(message_id)

            if not info:
                print("No unsubscribe information found in this email")
                print("The sender may not support List-Unsubscribe header")
                return

            print(f"\n=== Unsubscribe Info ===")
            print(f"Raw header: {info.get('raw_header', 'N/A')}")

            if info.get('url'):
                print(f"URL: {info['url']}")
            if info.get('mailto'):
                print(f"Email: {info['mailto']}")
            if info.get('one_click'):
                print("Supports: One-click unsubscribe (RFC 8058)")

            print()

        except Exception as e:
            print(f"Error getting unsubscribe info: {e}")

    def do_unsubscribe(self, args: str):
        """Unsubscribe from a mailing list
        Usage: unsubscribe <message-id> [--also-archive]

        This extracts the List-Unsubscribe header and attempts to:
        - Make HTTP request to unsubscribe URL (preferred), or
        - Send email to the unsubscribe address

        Examples:
            unsubscribe 18c5b2a4f2e1d8f0
            unsubscribe 18c5b2a4f2e1d8f0 --also-archive
        """
        parts = shlex.split(args) if args else []

        if not parts:
            print("Error: Message ID is required")
            return

        message_id = parts[0]
        also_archive = '--also-archive' in parts

        try:
            # Show what we're about to do
            info = self.client.get_unsubscribe_info(message_id)
            if not info:
                print("No unsubscribe information found in this email")
                return

            print(f"Found unsubscribe info:")
            if info.get('url'):
                print(f"  URL: {info['url']}")
            if info.get('mailto'):
                print(f"  Email: {info['mailto']}")

            confirm = input("Proceed with unsubscribe? (yes/no): ")
            if confirm.lower() != 'yes':
                print("Cancelled")
                return

            result = self.client.unsubscribe(message_id)

            if result['success']:
                print(f"Success: {result['message']}")
                if also_archive:
                    if self.client.archive_message(message_id):
                        print("Message archived")
            else:
                print(f"Failed: {result['message']}")

        except Exception as e:
            print(f"Error unsubscribing: {e}")

    def do_bulkunsub(self, args: str):
        """Bulk unsubscribe from multiple senders
        Usage: bulkunsub <query> [--limit N] [--also-archive]

        Finds emails matching the query and attempts to unsubscribe from each.
        Only one email per unique sender will be processed.

        Examples:
            bulkunsub from:newsletter@example.com
            bulkunsub "category:promotions" --limit 20 --also-archive
        """
        if not args.strip():
            print("Error: Query is required")
            print("Example: bulkunsub from:marketing@example.com")
            return

        parts = shlex.split(args)

        # Parse options
        limit = 10
        also_archive = False
        query_parts = []

        i = 0
        while i < len(parts):
            if parts[i] == '--limit':
                if i + 1 < len(parts):
                    i += 1
                    try:
                        limit = int(parts[i])
                    except ValueError:
                        print("Error: --limit requires a number")
                        return
            elif parts[i] == '--also-archive':
                also_archive = True
            else:
                query_parts.append(parts[i])
            i += 1

        query = ' '.join(query_parts)

        try:
            # Get matching messages
            print(f"Searching for: {query}")
            result = self.client.list_messages(query=query, max_results=limit)
            messages = result.get('messages', [])

            if not messages:
                print("No messages found")
                return

            print(f"Found {len(messages)} messages")

            # Track unique senders
            seen_senders = set()
            to_unsubscribe = []

            for msg_info in messages:
                msg_id = msg_info['id']
                parsed = self.client.get_parsed_message(msg_id)
                if not parsed:
                    continue

                sender = parsed.get('from', {}).get('email', '')
                if sender and sender not in seen_senders:
                    # Check if has unsubscribe info
                    unsub_info = self.client.get_unsubscribe_info(msg_id)
                    if unsub_info:
                        seen_senders.add(sender)
                        to_unsubscribe.append({
                            'message_id': msg_id,
                            'sender': sender,
                            'subject': parsed.get('subject', '(no subject)')[:50]
                        })

            if not to_unsubscribe:
                print("No emails with unsubscribe support found")
                return

            print(f"\nFound {len(to_unsubscribe)} unique senders to unsubscribe from:")
            for item in to_unsubscribe:
                print(f"  - {item['sender']}: {item['subject']}")

            confirm = input(f"\nUnsubscribe from all {len(to_unsubscribe)} senders? (yes/no): ")
            if confirm.lower() != 'yes':
                print("Cancelled")
                return

            # Process unsubscribes
            success_count = 0
            failed_count = 0

            for item in to_unsubscribe:
                print(f"Unsubscribing from {item['sender']}...", end=" ")
                result = self.client.unsubscribe(item['message_id'])

                if result['success']:
                    print(f"OK ({result['method']})")
                    success_count += 1
                    if also_archive:
                        self.client.archive_message(item['message_id'])
                else:
                    print(f"FAILED: {result['message']}")
                    failed_count += 1

            print(f"\nDone: {success_count} succeeded, {failed_count} failed")

        except Exception as e:
            print(f"Error in bulk unsubscribe: {e}")

    def do_exit(self, args: str):
        """Exit the REPL
        Usage: exit
        """
        print("Goodbye!")
        return True
    
    def do_quit(self, args: str):
        """Exit the REPL
        Usage: quit
        """
        return self.do_exit(args)
    
    def do_EOF(self, args: str):
        """Handle Ctrl+D"""
        print()
        return self.do_exit(args)
    
    def emptyline(self):
        """Handle empty line input"""
        pass
    
    def default(self, line: str):
        """Handle unknown commands"""
        print(f"Unknown command: {line}")
        print("Type 'help' for available commands")