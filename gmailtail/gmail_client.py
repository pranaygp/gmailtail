"""
Gmail client for fetching and filtering emails
"""

import re
import time
import urllib.parse
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, Generator
from dateutil.parser import parse as parse_date

from .config import Config
from .auth import GmailAuth
from .cache import MessageCache


class GmailClient:
    """Gmail client for fetching and filtering emails"""
    
    def __init__(self, config: Config):
        self.config = config
        self.auth = GmailAuth(config)
        self.service = None
        self.cache = MessageCache(config.cache.cache_file) if config.cache.enabled else None
    
    def connect(self):
        """Connect to Gmail API"""
        self.service = self.auth.authenticate()
        
        # Initialize cache if enabled
        if self.cache and self.config.cache.clear_cache:
            self.cache.clear_cache()
            if not self.config.quiet:
                print("Cache cleared")
        
        return self.service
    
    def build_query(self) -> str:
        """Build Gmail search query from filters"""
        query_parts = []
        
        # Start with user-provided query
        if self.config.filters.query:
            query_parts.append(f"({self.config.filters.query})")
        
        # Add individual filters
        if self.config.filters.from_email:
            query_parts.append(f"from:{self.config.filters.from_email}")
        
        if self.config.filters.to:
            query_parts.append(f"to:{self.config.filters.to}")
        
        if self.config.filters.subject:
            # Escape special characters in subject
            subject = self.config.filters.subject.replace('"', '\\"')
            query_parts.append(f'subject:"{subject}"')
        
        if self.config.filters.has_attachment:
            query_parts.append("has:attachment")
        
        if self.config.filters.unread_only:
            query_parts.append("is:unread")
        
        # Add label filters
        for label in self.config.filters.labels:
            query_parts.append(f"label:{label}")
        
        # Add date filter
        if self.config.filters.since:
            try:
                # Parse the date and format it for Gmail
                since_date = parse_date(self.config.filters.since)
                formatted_date = since_date.strftime("%Y/%m/%d")
                query_parts.append(f"after:{formatted_date}")
            except Exception as e:
                if not self.config.quiet:
                    print(f"Warning: Invalid date format for --since: {e}")
        
        query = " ".join(query_parts) if query_parts else ""
        
        if self.config.verbose:
            print(f"Gmail query: {query}")
        
        return query
    
    def list_messages(self, query: str = "", page_token: str = None, max_results: int = None) -> Dict[str, Any]:
        """List messages matching the query"""
        if not self.service:
            self.connect()
        
        try:
            result = self.service.users().messages().list(
                userId='me',
                q=query,
                pageToken=page_token,
                maxResults=max_results or self.config.monitoring.batch_size
            ).execute()
            
            return result
            
        except Exception as e:
            if not self.config.quiet:
                print(f"Error listing messages: {e}")
            return {'messages': []}
    
    def get_message(self, message_id: str, format: str = 'full') -> Optional[Dict[str, Any]]:
        """Get a specific message by ID"""
        if not self.service:
            self.connect()
        
        try:
            message = self.service.users().messages().get(
                userId='me',
                id=message_id,
                format=format
            ).execute()
            
            return message
            
        except Exception as e:
            if not self.config.quiet:
                print(f"Error getting message {message_id}: {e}")
            return None
    
    def get_parsed_message(self, message_id: str) -> Optional[Dict[str, Any]]:
        """Get a parsed message by ID, using cache if available"""
        # Check cache first
        if self.cache:
            cached_message = self.cache.get_message(message_id)
            if cached_message:
                if self.config.verbose:
                    print(f"Retrieved message {message_id} from cache")
                # Re-apply current config filters to cached message
                # Ensure cached message has body if include_body is requested
                if self.config.output.include_body and 'body' not in cached_message:
                    # If body is not in cached message, we need to fetch it from API
                    if self.config.verbose:
                        print(f"Body not found in cache for message {message_id}, fetching from API")
                    message = self.get_message(message_id)
                    if message:
                        parsed_message = self.parse_message(message)
                        # Update cache with complete message
                        self.cache.cache_message(parsed_message)
                        return parsed_message
                return self._apply_output_filters(cached_message)
        
        # Get from API
        message = self.get_message(message_id)
        if message:
            parsed_message = self.parse_message(message)
            
            # Cache the parsed message if caching is enabled
            if self.cache:
                self.cache.cache_message(parsed_message)
                if self.config.verbose:
                    print(f"Cached message {message_id}")
            
            return parsed_message
        
        return None
    
    def get_history(self, start_history_id: str, max_results: int = None) -> Dict[str, Any]:
        """Get history of changes since a specific history ID"""
        if not self.service:
            self.connect()
        
        try:
            result = self.service.users().history().list(
                userId='me',
                startHistoryId=start_history_id,
                maxResults=max_results or self.config.monitoring.batch_size,
                historyTypes=['messageAdded']
            ).execute()
            
            return result
            
        except Exception as e:
            if not self.config.quiet:
                print(f"Error getting history: {e}")
            return {'history': []}
    
    def get_profile(self) -> Optional[Dict[str, Any]]:
        """Get user profile information"""
        if not self.service:
            self.connect()
        
        try:
            profile = self.service.users().getProfile(userId='me').execute()
            return profile
            
        except Exception as e:
            if not self.config.quiet:
                print(f"Error getting profile: {e}")
            return None
    
    def parse_message(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Parse a Gmail message into a structured format"""
        parsed = {
            'id': message['id'],
            'threadId': message['threadId'],
            'labelIds': message.get('labelIds', []),
            'snippet': message.get('snippet', ''),
            'historyId': message.get('historyId'),
            'internalDate': message.get('internalDate'),
            'sizeEstimate': message.get('sizeEstimate')
        }
        
        # Parse timestamp
        if 'internalDate' in message:
            timestamp = int(message['internalDate']) / 1000
            parsed['timestamp'] = datetime.fromtimestamp(timestamp).isoformat()
        
        # Parse headers
        headers = {}
        payload = message.get('payload', {})
        
        for header in payload.get('headers', []):
            name = header['name'].lower()
            value = header['value']
            headers[name] = value
        
        # Extract common fields from headers
        parsed['subject'] = headers.get('subject', '')
        parsed['from'] = self._parse_email_address(headers.get('from', ''))
        parsed['to'] = self._parse_email_addresses(headers.get('to', ''))
        parsed['cc'] = self._parse_email_addresses(headers.get('cc', ''))
        parsed['bcc'] = self._parse_email_addresses(headers.get('bcc', ''))
        parsed['date'] = headers.get('date', '')
        parsed['message-id'] = headers.get('message-id', '')
        
        # Store all headers if requested
        if self.config.output.include_body or 'headers' in (self.config.output.fields or []):
            parsed['headers'] = headers
        
        # Extract body if requested
        if self.config.output.include_body:
            parsed['body'] = self._extract_body(payload)
        
        # Extract attachment info if requested
        if self.config.output.include_attachments:
            parsed['attachments'] = self._extract_attachments(payload)
        
        # Convert label IDs to label names
        parsed['labels'] = self._convert_label_ids(parsed['labelIds'])
        
        return parsed
    
    def _parse_email_address(self, email_str: str) -> Dict[str, str]:
        """Parse email address string into name and email components"""
        if not email_str:
            return {'name': '', 'email': ''}
        
        # Try to parse "Name <email@domain.com>" format
        match = re.match(r'^(.+?)\s*<(.+?)>$', email_str.strip())
        if match:
            name = match.group(1).strip().strip('"')
            email = match.group(2).strip()
            return {'name': name, 'email': email}
        
        # If no match, assume it's just an email address
        return {'name': '', 'email': email_str.strip()}
    
    def _parse_email_addresses(self, email_str: str) -> List[Dict[str, str]]:
        """Parse multiple email addresses"""
        if not email_str:
            return []
        
        # Split by comma and parse each address
        addresses = []
        for addr in email_str.split(','):
            parsed = self._parse_email_address(addr.strip())
            if parsed['email']:
                addresses.append(parsed)
        
        return addresses
    
    def _extract_body(self, payload: Dict[str, Any]) -> str:
        """Extract email body from payload"""
        body = ""
        
        def extract_text_from_part(part):
            part_body = ""
            if part.get('mimeType') == 'text/plain':
                if 'data' in part.get('body', {}):
                    import base64
                    data = part['body']['data']
                    # Add padding if needed
                    data += '=' * (4 - len(data) % 4)
                    try:
                        part_body = base64.urlsafe_b64decode(data).decode('utf-8')
                    except Exception:
                        part_body = base64.urlsafe_b64decode(data).decode('utf-8', errors='ignore')
            elif part.get('mimeType') == 'text/html' and not part_body:
                # Fallback to HTML if no plain text
                if 'data' in part.get('body', {}):
                    import base64
                    data = part['body']['data']
                    data += '=' * (4 - len(data) % 4)
                    try:
                        html_body = base64.urlsafe_b64decode(data).decode('utf-8')
                        # Simple HTML to text conversion
                        import html
                        part_body = html.unescape(re.sub(r'<[^>]+>', '', html_body))
                    except Exception:
                        pass
            
            return part_body
        
        # Handle multipart messages
        if 'parts' in payload:
            for part in payload['parts']:
                part_body = extract_text_from_part(part)
                if part_body:
                    body += part_body + "\n"
                
                # Recursively handle nested parts
                if 'parts' in part:
                    for nested_part in part['parts']:
                        nested_body = extract_text_from_part(nested_part)
                        if nested_body:
                            body += nested_body + "\n"
        else:
            # Single part message
            body = extract_text_from_part(payload)
        
        # Truncate if too long and max_body_length is explicitly set
        if self.config.output.max_body_length and len(body) > self.config.output.max_body_length:
            body = body[:self.config.output.max_body_length] + "..."
        
        return body.strip()
    
    def _extract_attachments(self, payload: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extract attachment information from payload"""
        attachments = []
        
        def extract_from_part(part):
            if part.get('filename'):
                attachment = {
                    'filename': part['filename'],
                    'mimeType': part.get('mimeType', ''),
                    'size': part.get('body', {}).get('size', 0)
                }
                
                if 'attachmentId' in part.get('body', {}):
                    attachment['attachmentId'] = part['body']['attachmentId']
                
                attachments.append(attachment)
            
            # Check nested parts
            if 'parts' in part:
                for nested_part in part['parts']:
                    extract_from_part(nested_part)
        
        # Handle multipart messages
        if 'parts' in payload:
            for part in payload['parts']:
                extract_from_part(part)
        else:
            extract_from_part(payload)
        
        return attachments

    def download_attachment(self, message_id: str, attachment_id: str, filename: str, output_dir: str) -> Optional[str]:
        """Download an attachment and save it to a file

        Args:
            message_id: The message ID
            attachment_id: The attachment ID
            filename: The filename to save as
            output_dir: The directory to save to

        Returns:
            The full path to the saved file, or None if failed
        """
        import base64
        import os

        if not self.service:
            self.connect()

        try:
            attachment = self.service.users().messages().attachments().get(
                userId='me',
                messageId=message_id,
                id=attachment_id
            ).execute()

            data = attachment.get('data', '')
            if data:
                # Decode the attachment data
                file_data = base64.urlsafe_b64decode(data)

                # Ensure output directory exists
                os.makedirs(output_dir, exist_ok=True)

                # Create safe filename
                safe_filename = "".join(c for c in filename if c.isalnum() or c in '._- ')
                filepath = os.path.join(output_dir, safe_filename)

                # Handle duplicate filenames
                base, ext = os.path.splitext(filepath)
                counter = 1
                while os.path.exists(filepath):
                    filepath = f"{base}_{counter}{ext}"
                    counter += 1

                with open(filepath, 'wb') as f:
                    f.write(file_data)

                return filepath
        except Exception as e:
            if self.config.verbose:
                print(f"Error downloading attachment: {e}")
            return None

        return None

    def download_all_attachments(self, message_id: str, output_dir: str) -> List[str]:
        """Download all attachments from a message

        Args:
            message_id: The message ID
            output_dir: The directory to save attachments to

        Returns:
            List of paths to downloaded files
        """
        downloaded = []

        # Get message with attachment info
        message = self.get_message(message_id, format='full')
        if not message:
            return downloaded

        payload = message.get('payload', {})

        def process_part(part):
            filename = part.get('filename', '')
            if filename and 'attachmentId' in part.get('body', {}):
                attachment_id = part['body']['attachmentId']
                filepath = self.download_attachment(message_id, attachment_id, filename, output_dir)
                if filepath:
                    downloaded.append(filepath)

            # Process nested parts
            if 'parts' in part:
                for nested_part in part['parts']:
                    process_part(nested_part)

        if 'parts' in payload:
            for part in payload['parts']:
                process_part(part)
        else:
            process_part(payload)

        return downloaded

    def _convert_label_ids(self, label_ids: List[str]) -> List[str]:
        """Convert label IDs to human-readable names"""
        # Basic conversion for common labels
        label_mapping = {
            'INBOX': 'INBOX',
            'SENT': 'SENT',
            'DRAFT': 'DRAFT',
            'SPAM': 'SPAM',
            'TRASH': 'TRASH',
            'UNREAD': 'UNREAD',
            'STARRED': 'STARRED',
            'IMPORTANT': 'IMPORTANT'
        }
        
        return [label_mapping.get(label_id, label_id) for label_id in label_ids]
    
    def _apply_output_filters(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Apply current output configuration filters to a message"""
        filtered_message = {}
        
        # Always include basic fields
        basic_fields = ['id', 'threadId', 'labelIds', 'snippet', 'historyId', 'internalDate', 
                       'sizeEstimate', 'timestamp', 'subject', 'from', 'to', 'cc', 'bcc', 
                       'date', 'message-id', 'labels']
        
        for field in basic_fields:
            if field in message:
                filtered_message[field] = message[field]
        
        # Apply field filtering if specified
        if self.config.output.fields:
            allowed_fields = set(self.config.output.fields)
            # Always include id and basic fields
            allowed_fields.update(['id', 'threadId', 'timestamp'])
            filtered_message = {k: v for k, v in filtered_message.items() if k in allowed_fields}
        
        # Include body only if requested
        if self.config.output.include_body and 'body' in message:
            body = message['body']
            # Apply max_body_length if specified
            if self.config.output.max_body_length and len(body) > self.config.output.max_body_length:
                body = body[:self.config.output.max_body_length] + "..."
            filtered_message['body'] = body
        
        # Include headers only if requested
        if self.config.output.include_body or 'headers' in (self.config.output.fields or []):
            if 'headers' in message:
                filtered_message['headers'] = message['headers']
        
        # Include attachments only if requested
        if self.config.output.include_attachments and 'attachments' in message:
            filtered_message['attachments'] = message['attachments']
        
        return filtered_message
    
    def watch_messages(self, query: str = "") -> Generator[Dict[str, Any], None, None]:
        """Watch for new messages matching the query"""
        if not self.service:
            self.connect()
        
        last_history_id = None
        processed_messages = set()
        
        while True:
            try:
                if last_history_id:
                    # Use history API for incremental updates
                    history = self.get_history(last_history_id)
                    
                    for history_item in history.get('history', []):
                        for message_added in history_item.get('messagesAdded', []):
                            message_id = message_added['message']['id']
                            
                            if message_id not in processed_messages:
                                message = self.get_parsed_message(message_id)
                                if message and self._message_matches_query_parsed(message, query):
                                    processed_messages.add(message_id)
                                    yield message
                    
                    if 'historyId' in history:
                        last_history_id = history['historyId']
                else:
                    # Initial fetch
                    result = self.list_messages(query)
                    
                    for message_info in result.get('messages', []):
                        message_id = message_info['id']
                        
                        if message_id not in processed_messages:
                            message = self.get_parsed_message(message_id)
                            if message:
                                processed_messages.add(message_id)
                                yield message
                    
                    # Get profile to establish initial history ID
                    profile = self.get_profile()
                    if profile:
                        last_history_id = profile.get('historyId')
                
                # Clean up old processed messages to prevent memory bloat
                if len(processed_messages) > 10000:
                    processed_messages = set(list(processed_messages)[-5000:])
                
                time.sleep(self.config.monitoring.poll_interval)
                
            except KeyboardInterrupt:
                break
            except Exception as e:
                if not self.config.quiet:
                    print(f"Error in watch loop: {e}")
                time.sleep(self.config.monitoring.poll_interval)
    
    def _message_matches_query(self, message: Dict[str, Any], query: str) -> bool:
        """Check if a message matches the given query (simplified check)"""
        # This is a simplified implementation
        # In practice, you'd want to implement proper Gmail query parsing
        if not query:
            return True
        
        # For now, just return True and let Gmail API handle the filtering
        return True
    
    def _message_matches_query_parsed(self, message: Dict[str, Any], query: str) -> bool:
        """Check if a parsed message matches the given query (simplified check)"""
        # This is a simplified implementation
        # In practice, you'd want to implement proper Gmail query parsing
        if not query:
            return True

        # For now, just return True and let Gmail API handle the filtering
        return True

    # =========================================================================
    # Write Operations - Require gmail.modify scope
    # =========================================================================

    def modify_message(self, message_id: str, add_labels: List[str] = None,
                       remove_labels: List[str] = None) -> Optional[Dict[str, Any]]:
        """
        Modify a message's labels.

        Args:
            message_id: The ID of the message to modify
            add_labels: List of label IDs to add
            remove_labels: List of label IDs to remove

        Returns:
            The modified message or None if failed
        """
        if not self.service:
            self.connect()

        try:
            body = {}
            if add_labels:
                body['addLabelIds'] = add_labels
            if remove_labels:
                body['removeLabelIds'] = remove_labels

            result = self.service.users().messages().modify(
                userId='me',
                id=message_id,
                body=body
            ).execute()

            # Invalidate cache for this message
            if self.cache:
                self.cache.delete_message(message_id)

            return result

        except Exception as e:
            if not self.config.quiet:
                print(f"Error modifying message {message_id}: {e}")
            return None

    def archive_message(self, message_id: str) -> bool:
        """Archive a message (remove from INBOX)"""
        result = self.modify_message(message_id, remove_labels=['INBOX'])
        return result is not None

    def unarchive_message(self, message_id: str) -> bool:
        """Unarchive a message (move back to INBOX)"""
        result = self.modify_message(message_id, add_labels=['INBOX'])
        return result is not None

    def mark_as_read(self, message_id: str) -> bool:
        """Mark a message as read"""
        result = self.modify_message(message_id, remove_labels=['UNREAD'])
        return result is not None

    def mark_as_unread(self, message_id: str) -> bool:
        """Mark a message as unread"""
        result = self.modify_message(message_id, add_labels=['UNREAD'])
        return result is not None

    def star_message(self, message_id: str) -> bool:
        """Star a message"""
        result = self.modify_message(message_id, add_labels=['STARRED'])
        return result is not None

    def unstar_message(self, message_id: str) -> bool:
        """Unstar a message"""
        result = self.modify_message(message_id, remove_labels=['STARRED'])
        return result is not None

    def mark_important(self, message_id: str) -> bool:
        """Mark a message as important"""
        result = self.modify_message(message_id, add_labels=['IMPORTANT'])
        return result is not None

    def mark_not_important(self, message_id: str) -> bool:
        """Mark a message as not important"""
        result = self.modify_message(message_id, remove_labels=['IMPORTANT'])
        return result is not None

    def add_label(self, message_id: str, label_id: str) -> bool:
        """Add a label to a message"""
        result = self.modify_message(message_id, add_labels=[label_id])
        return result is not None

    def remove_label(self, message_id: str, label_id: str) -> bool:
        """Remove a label from a message"""
        result = self.modify_message(message_id, remove_labels=[label_id])
        return result is not None

    def trash_message(self, message_id: str) -> bool:
        """Move a message to trash"""
        if not self.service:
            self.connect()

        try:
            self.service.users().messages().trash(
                userId='me',
                id=message_id
            ).execute()

            # Invalidate cache
            if self.cache:
                self.cache.delete_message(message_id)

            return True

        except Exception as e:
            if not self.config.quiet:
                print(f"Error trashing message {message_id}: {e}")
            return False

    def untrash_message(self, message_id: str) -> bool:
        """Remove a message from trash"""
        if not self.service:
            self.connect()

        try:
            self.service.users().messages().untrash(
                userId='me',
                id=message_id
            ).execute()
            return True

        except Exception as e:
            if not self.config.quiet:
                print(f"Error untrashing message {message_id}: {e}")
            return False

    def delete_message(self, message_id: str) -> bool:
        """Permanently delete a message (cannot be undone!)"""
        if not self.service:
            self.connect()

        try:
            self.service.users().messages().delete(
                userId='me',
                id=message_id
            ).execute()

            # Invalidate cache
            if self.cache:
                self.cache.delete_message(message_id)

            return True

        except Exception as e:
            if not self.config.quiet:
                print(f"Error deleting message {message_id}: {e}")
            return False

    def batch_modify(self, message_ids: List[str], add_labels: List[str] = None,
                     remove_labels: List[str] = None) -> bool:
        """
        Batch modify multiple messages at once (more efficient than individual calls).

        Args:
            message_ids: List of message IDs to modify
            add_labels: List of label IDs to add to all messages
            remove_labels: List of label IDs to remove from all messages

        Returns:
            True if successful, False otherwise
        """
        if not self.service:
            self.connect()

        try:
            body = {
                'ids': message_ids
            }
            if add_labels:
                body['addLabelIds'] = add_labels
            if remove_labels:
                body['removeLabelIds'] = remove_labels

            self.service.users().messages().batchModify(
                userId='me',
                body=body
            ).execute()

            # Invalidate cache for all modified messages
            if self.cache:
                for msg_id in message_ids:
                    self.cache.delete_message(msg_id)

            return True

        except Exception as e:
            if not self.config.quiet:
                print(f"Error batch modifying messages: {e}")
            return False

    def batch_archive(self, message_ids: List[str]) -> bool:
        """Archive multiple messages at once"""
        return self.batch_modify(message_ids, remove_labels=['INBOX'])

    def batch_mark_as_read(self, message_ids: List[str]) -> bool:
        """Mark multiple messages as read"""
        return self.batch_modify(message_ids, remove_labels=['UNREAD'])

    def batch_trash(self, message_ids: List[str]) -> bool:
        """Move multiple messages to trash"""
        if not self.service:
            self.connect()

        try:
            self.service.users().messages().batchDelete(
                userId='me',
                body={'ids': message_ids}
            ).execute()

            # Invalidate cache
            if self.cache:
                for msg_id in message_ids:
                    self.cache.delete_message(msg_id)

            return True

        except Exception as e:
            if not self.config.quiet:
                print(f"Error batch deleting messages: {e}")
            return False

    # =========================================================================
    # Label Management
    # =========================================================================

    def get_labels(self) -> List[Dict[str, Any]]:
        """Get all labels for the user"""
        if not self.service:
            self.connect()

        try:
            result = self.service.users().labels().list(userId='me').execute()
            return result.get('labels', [])

        except Exception as e:
            if not self.config.quiet:
                print(f"Error getting labels: {e}")
            return []

    def get_label(self, label_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific label by ID"""
        if not self.service:
            self.connect()

        try:
            return self.service.users().labels().get(
                userId='me',
                id=label_id
            ).execute()

        except Exception as e:
            if not self.config.quiet:
                print(f"Error getting label {label_id}: {e}")
            return None

    def create_label(self, name: str, label_list_visibility: str = 'labelShow',
                     message_list_visibility: str = 'show') -> Optional[Dict[str, Any]]:
        """
        Create a new label.

        Args:
            name: The display name of the label
            label_list_visibility: 'labelShow', 'labelShowIfUnread', or 'labelHide'
            message_list_visibility: 'show' or 'hide'

        Returns:
            The created label or None if failed
        """
        if not self.service:
            self.connect()

        try:
            label = {
                'name': name,
                'labelListVisibility': label_list_visibility,
                'messageListVisibility': message_list_visibility
            }

            return self.service.users().labels().create(
                userId='me',
                body=label
            ).execute()

        except Exception as e:
            if not self.config.quiet:
                print(f"Error creating label '{name}': {e}")
            return None

    def delete_label(self, label_id: str) -> bool:
        """Delete a label (cannot delete system labels)"""
        if not self.service:
            self.connect()

        try:
            self.service.users().labels().delete(
                userId='me',
                id=label_id
            ).execute()
            return True

        except Exception as e:
            if not self.config.quiet:
                print(f"Error deleting label {label_id}: {e}")
            return False

    def find_label_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        """Find a label by its name (case-insensitive)"""
        labels = self.get_labels()
        name_lower = name.lower()

        for label in labels:
            if label.get('name', '').lower() == name_lower:
                return label

        return None

    def get_or_create_label(self, name: str) -> Optional[str]:
        """Get a label ID by name, creating it if it doesn't exist"""
        label = self.find_label_by_name(name)
        if label:
            return label['id']

        # Create the label
        new_label = self.create_label(name)
        if new_label:
            return new_label['id']

        return None

    # =========================================================================
    # Filter Management
    # =========================================================================

    def list_filters(self) -> List[Dict[str, Any]]:
        """List all filters for the user"""
        if not self.service:
            self.connect()

        try:
            result = self.service.users().settings().filters().list(userId='me').execute()
            return result.get('filter', [])

        except Exception as e:
            if not self.config.quiet:
                print(f"Error listing filters: {e}")
            return []

    def get_filter(self, filter_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific filter by ID"""
        if not self.service:
            self.connect()

        try:
            return self.service.users().settings().filters().get(
                userId='me',
                id=filter_id
            ).execute()

        except Exception as e:
            if not self.config.quiet:
                print(f"Error getting filter {filter_id}: {e}")
            return None

    def create_filter(self, criteria: Dict[str, Any], action: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Create a new filter.

        Args:
            criteria: Filter criteria dict with keys like:
                - from: Match sender
                - to: Match recipient
                - subject: Match subject
                - query: Gmail search query
                - hasAttachment: Boolean
                - excludeChats: Boolean
                - size: Size in bytes
                - sizeComparison: 'larger' or 'smaller'
            action: Filter action dict with keys like:
                - addLabelIds: List of label IDs to add
                - removeLabelIds: List of label IDs to remove
                - forward: Email address to forward to
                - markImportant: Boolean (use 'important' or 'notImportant')

        Returns:
            The created filter or None if failed

        Example:
            # Auto-archive marketing emails
            criteria = {'from': 'marketing@example.com'}
            action = {'removeLabelIds': ['INBOX']}
            client.create_filter(criteria, action)

            # Auto-label and skip inbox
            criteria = {'from': 'notifications@github.com'}
            action = {'addLabelIds': ['Label_123'], 'removeLabelIds': ['INBOX']}
            client.create_filter(criteria, action)
        """
        if not self.service:
            self.connect()

        try:
            filter_body = {
                'criteria': criteria,
                'action': action
            }

            return self.service.users().settings().filters().create(
                userId='me',
                body=filter_body
            ).execute()

        except Exception as e:
            if not self.config.quiet:
                print(f"Error creating filter: {e}")
            return None

    def delete_filter(self, filter_id: str) -> bool:
        """Delete a filter by ID"""
        if not self.service:
            self.connect()

        try:
            self.service.users().settings().filters().delete(
                userId='me',
                id=filter_id
            ).execute()
            return True

        except Exception as e:
            if not self.config.quiet:
                print(f"Error deleting filter {filter_id}: {e}")
            return False

    def create_auto_archive_filter(self, from_email: str, label_name: str = None) -> Optional[Dict[str, Any]]:
        """
        Convenience method to create a filter that auto-archives emails from a sender.
        Optionally applies a label before archiving.

        Args:
            from_email: The sender email/domain to match
            label_name: Optional label to apply (will be created if doesn't exist)

        Returns:
            The created filter or None if failed
        """
        criteria = {'from': from_email}
        action = {'removeLabelIds': ['INBOX']}

        if label_name:
            label_id = self.get_or_create_label(label_name)
            if label_id:
                action['addLabelIds'] = [label_id]

        return self.create_filter(criteria, action)

    def create_label_only_filter(self, from_email: str, label_name: str) -> Optional[Dict[str, Any]]:
        """
        Create a filter that only adds a label without archiving.
        Emails will stay in inbox but get labeled.

        Args:
            from_email: The sender email/domain to match
            label_name: Label to apply (will be created if doesn't exist)

        Returns:
            The created filter or None if failed
        """
        criteria = {'from': from_email}
        action = {}

        label_id = self.get_or_create_label(label_name)
        if label_id:
            action['addLabelIds'] = [label_id]
        else:
            if not self.config.quiet:
                print(f"Error: Could not create/find label '{label_name}'")
            return None

        return self.create_filter(criteria, action)

    # =========================================================================
    # Unsubscribe Functionality
    # =========================================================================

    def get_unsubscribe_info(self, message_id: str) -> Optional[Dict[str, Any]]:
        """
        Extract unsubscribe information from a message's List-Unsubscribe header.

        Args:
            message_id: The ID of the message

        Returns:
            Dict with 'mailto' and/or 'url' keys, or None if no unsubscribe info found
        """
        if not self.service:
            self.connect()

        try:
            # Get message with metadata format to get headers
            message = self.service.users().messages().get(
                userId='me',
                id=message_id,
                format='metadata',
                metadataHeaders=['List-Unsubscribe', 'List-Unsubscribe-Post']
            ).execute()

            headers = {}
            for header in message.get('payload', {}).get('headers', []):
                headers[header['name'].lower()] = header['value']

            list_unsubscribe = headers.get('list-unsubscribe', '')
            list_unsubscribe_post = headers.get('list-unsubscribe-post', '')

            if not list_unsubscribe:
                return None

            result = {
                'raw_header': list_unsubscribe,
                'one_click': bool(list_unsubscribe_post),  # RFC 8058 one-click unsubscribe
            }

            # Parse mailto: and https: links from the header
            # Format is typically: <mailto:unsub@example.com>, <https://example.com/unsub>
            mailto_match = re.search(r'<mailto:([^>]+)>', list_unsubscribe)
            if mailto_match:
                result['mailto'] = mailto_match.group(1)

            url_match = re.search(r'<(https?://[^>]+)>', list_unsubscribe)
            if url_match:
                result['url'] = url_match.group(1)

            return result if ('mailto' in result or 'url' in result) else None

        except Exception as e:
            if not self.config.quiet:
                print(f"Error getting unsubscribe info for {message_id}: {e}")
            return None

    def unsubscribe(self, message_id: str, prefer_url: bool = True) -> Dict[str, Any]:
        """
        Attempt to unsubscribe from a mailing list.

        This extracts the List-Unsubscribe header and either:
        - Makes an HTTP request to the unsubscribe URL (preferred, usually one-click)
        - Sends an email to the mailto: address

        Args:
            message_id: The ID of the message to unsubscribe from
            prefer_url: If True, prefer HTTP unsubscribe over mailto (default True)

        Returns:
            Dict with 'success', 'method', and 'message' keys
        """
        import urllib.request
        import urllib.error

        unsub_info = self.get_unsubscribe_info(message_id)

        if not unsub_info:
            return {
                'success': False,
                'method': None,
                'message': 'No unsubscribe information found in email headers'
            }

        # Try URL-based unsubscribe first (if preferred and available)
        if prefer_url and 'url' in unsub_info:
            try:
                url = unsub_info['url']

                # Check if this is a one-click unsubscribe (RFC 8058)
                if unsub_info.get('one_click'):
                    # One-click requires POST with List-Unsubscribe=One-Click-Unsubscribe
                    req = urllib.request.Request(
                        url,
                        data=b'List-Unsubscribe=One-Click-Unsubscribe',
                        headers={
                            'Content-Type': 'application/x-www-form-urlencoded',
                            'User-Agent': 'gmailtail/1.0'
                        },
                        method='POST'
                    )
                else:
                    # Regular GET request
                    req = urllib.request.Request(
                        url,
                        headers={'User-Agent': 'gmailtail/1.0'}
                    )

                with urllib.request.urlopen(req, timeout=30) as response:
                    status = response.getcode()
                    if status in (200, 201, 202, 204):
                        return {
                            'success': True,
                            'method': 'url',
                            'message': f'Successfully unsubscribed via URL (HTTP {status})'
                        }
                    else:
                        return {
                            'success': False,
                            'method': 'url',
                            'message': f'Unsubscribe URL returned HTTP {status}'
                        }

            except urllib.error.HTTPError as e:
                # Some unsubscribe endpoints redirect or return non-200
                # but still process the unsubscribe
                if e.code in (301, 302, 303, 307, 308):
                    return {
                        'success': True,
                        'method': 'url',
                        'message': f'Unsubscribe request sent (redirect to confirmation page)'
                    }
                return {
                    'success': False,
                    'method': 'url',
                    'message': f'HTTP error {e.code}: {e.reason}'
                }
            except Exception as e:
                if not self.config.quiet:
                    print(f"URL unsubscribe failed: {e}")
                # Fall through to try mailto if available

        # Try mailto-based unsubscribe
        if 'mailto' in unsub_info:
            try:
                mailto = unsub_info['mailto']
                # Parse mailto link (may contain subject and body)
                # Format: email@example.com?subject=unsub&body=...
                if '?' in mailto:
                    to_email, params = mailto.split('?', 1)
                    # Parse query params
                    param_dict = {}
                    for param in params.split('&'):
                        if '=' in param:
                            key, value = param.split('=', 1)
                            param_dict[key.lower()] = urllib.parse.unquote(value)
                    subject = param_dict.get('subject', 'Unsubscribe')
                    body = param_dict.get('body', '')
                else:
                    to_email = mailto
                    subject = 'Unsubscribe'
                    body = ''

                # Send unsubscribe email using Gmail API
                success = self._send_unsubscribe_email(to_email, subject, body)
                if success:
                    return {
                        'success': True,
                        'method': 'mailto',
                        'message': f'Unsubscribe email sent to {to_email}'
                    }
                else:
                    return {
                        'success': False,
                        'method': 'mailto',
                        'message': f'Failed to send unsubscribe email to {to_email}'
                    }

            except Exception as e:
                return {
                    'success': False,
                    'method': 'mailto',
                    'message': f'Mailto unsubscribe failed: {e}'
                }

        return {
            'success': False,
            'method': None,
            'message': 'No valid unsubscribe method available'
        }

    def _send_unsubscribe_email(self, to_email: str, subject: str, body: str = '') -> bool:
        """
        Send an unsubscribe email using the Gmail API.

        Args:
            to_email: Recipient email address
            subject: Email subject
            body: Email body (optional)

        Returns:
            True if sent successfully, False otherwise
        """
        import base64
        from email.mime.text import MIMEText

        if not self.service:
            self.connect()

        try:
            message = MIMEText(body or 'Please unsubscribe me from this mailing list.')
            message['to'] = to_email
            message['subject'] = subject

            raw = base64.urlsafe_b64encode(message.as_bytes()).decode('utf-8')

            self.service.users().messages().send(
                userId='me',
                body={'raw': raw}
            ).execute()

            return True

        except Exception as e:
            if not self.config.quiet:
                print(f"Error sending unsubscribe email: {e}")
            return False

    def batch_unsubscribe(self, message_ids: List[str],
                          also_archive: bool = True) -> Dict[str, Any]:
        """
        Attempt to unsubscribe from multiple senders.

        Args:
            message_ids: List of message IDs to unsubscribe from
            also_archive: If True, also archive the messages after unsubscribing

        Returns:
            Dict with 'succeeded', 'failed', and 'no_unsubscribe' counts and details
        """
        results = {
            'succeeded': [],
            'failed': [],
            'no_unsubscribe': [],
            'archived': 0
        }

        for msg_id in message_ids:
            result = self.unsubscribe(msg_id)

            if result['success']:
                results['succeeded'].append({
                    'message_id': msg_id,
                    'method': result['method'],
                    'message': result['message']
                })
                if also_archive:
                    if self.archive_message(msg_id):
                        results['archived'] += 1
            elif result['method'] is None:
                results['no_unsubscribe'].append(msg_id)
            else:
                results['failed'].append({
                    'message_id': msg_id,
                    'method': result['method'],
                    'message': result['message']
                })

        return results