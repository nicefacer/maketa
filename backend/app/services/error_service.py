from typing import Dict, Optional
import uuid
from app.core.database import db


class ErrorHandler:
    def __init__(self):
        self.retry_config = {
            'scrape': {'max_retries': 3, 'backoff': 300},  # 5 minutes
            'email': {'max_retries': 5, 'backoff': 60},    # 1 minute
            'api': {'max_retries': 3, 'backoff': 60}       # 1 minute
        }
    
    async def handle_error(self, error_type: str, error: Exception, context: Dict):
        """
        Handle error based on type and severity
        """
        error_id = uuid.uuid4()
        
        # Log error
        await self.log_error(error_id, error_type, str(error), context)
        
        # Determine severity
        severity = self._determine_severity(error_type, error)
        
        # Take action based on severity
        if severity == 'critical':
            await self.send_critical_alert(error_id, error_type, error, context)
        elif severity == 'high':
            await self.queue_for_review(error_id, context)
        elif severity == 'medium':
            await self.log_for_review(error_id, context)
    
    def _determine_severity(self, error_type: str, error: Exception) -> str:
        """
        Determine error severity
        """
        critical_errors = [
            'domain_blacklisted',
            'api_key_invalid',
            'database_connection_failed'
        ]
        
        if error_type in critical_errors:
            return 'critical'
        
        if 'rate_limit' in str(error).lower():
            return 'high'
        
        if 'timeout' in str(error).lower():
            return 'medium'
        
        return 'low'
    
    async def log_error(self, error_id: uuid.UUID, error_type: str, error_message: str, context: Dict):
        """
        Log error to database
        """
        severity = self._determine_severity(error_type, Exception(error_message))
        
        await db.execute(
            """INSERT INTO error_logs (error_type, error_message, severity, context, occurred_at)
               VALUES ($1, $2, $3, $4, NOW())""",
            error_type,
            error_message,
            severity,
            context
        )
    
    async def send_critical_alert(self, error_id: uuid.UUID, error_type: str, error: Exception, context: Dict):
        """
        Send critical alert to admin
        """
        message = f"""
        CRITICAL ERROR: {error_type}
        Error ID: {error_id}
        Error: {str(error)}
        Context: {context}
        
        Immediate action required.
        """
        
        # Log critical alert
        await db.execute(
            """INSERT INTO error_logs (error_type, error_message, severity, context)
               VALUES ($1, $2, $3, $4)""",
            "critical_alert",
            message,
            "critical",
            {"error_id": str(error_id)}
        )
        
        # In production, send email/Slack alert
        print(f"CRITICAL ALERT: {message}")
    
    async def queue_for_review(self, error_id: uuid.UUID, context: Dict):
        """
        Queue error for admin review
        """
        print(f"Error {error_id} queued for review: {context}")
    
    async def log_for_review(self, error_id: uuid.UUID, context: Dict):
        """
        Log error for later review
        """
        print(f"Error {error_id} logged for review: {context}")
    
    async def get_unresolved_errors(self, severity: Optional[str] = None) -> list:
        """
        Get unresolved errors
        """
        if severity:
            query = """
                SELECT * FROM error_logs 
                WHERE resolved = false AND severity = $1
                ORDER BY occurred_at DESC
            """
            rows = await db.fetch(query, severity)
        else:
            query = """
                SELECT * FROM error_logs 
                WHERE resolved = false
                ORDER BY occurred_at DESC
            """
            rows = await db.fetch(query)
        
        return [dict(row) for row in rows]
    
    async def resolve_error(self, error_id: uuid.UUID, resolution_notes: str):
        """
        Mark error as resolved
        """
        from datetime import datetime
        
        await db.execute(
            """UPDATE error_logs 
               SET resolved = true, resolved_at = $1, resolution_notes = $2
               WHERE id = $3""",
            datetime.utcnow(),
            resolution_notes,
            error_id
        )


class DomainHealthMonitor:
    async def check_domain_reputation(self):
        """
        Weekly check of domain reputation
        """
        # Check against major blacklists
        blacklists = [
            'spamhaus.org',
            'spamcop.net',
            'barracudacentral.org'
        ]
        
        from app.core.config import settings
        domain = settings.SMTP_USER.split('@')[-1] if settings.SMTP_USER else 'example.com'
        is_blacklisted = False
        
        for blacklist in blacklists:
            if await self._check_blacklist(domain, blacklist):
                is_blacklisted = True
                await self.send_blacklist_alert(domain, blacklist)
        
        # Log result
        await db.execute(
            """INSERT INTO error_logs (error_type, error_message, severity, context)
               VALUES ($1, $2, $3, $4)""",
            "domain_health_check",
            f"Domain {domain} health check: {'BLACKLISTED' if is_blacklisted else 'CLEAN'}",
            "critical" if is_blacklisted else "low",
            {"domain": domain, "blacklisted": is_blacklisted}
        )
        
        return not is_blacklisted
    
    async def _check_blacklist(self, domain: str, blacklist: str) -> bool:
        """
        Check if domain is listed on specific blacklist
        """
        # Placeholder for actual blacklist checking
        # This would integrate with DNS-based blacklist checking APIs
        return False
    
    async def send_blacklist_alert(self, domain: str, blacklist: str):
        """
        Send alert when domain is blacklisted
        """
        message = f"DOMAIN BLACKLISTED: {domain} found on {blacklist}"
        
        await db.execute(
            """INSERT INTO error_logs (error_type, error_message, severity, context)
               VALUES ($1, $2, $3, $4)""",
            "domain_blacklisted",
            message,
            "critical",
            {"domain": domain, "blacklist": blacklist}
        )
        
        print(f"CRITICAL: {message}")
