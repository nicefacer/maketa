from typing import List, Dict
import uuid
from app.core.database import db


class MetricsService:
    @staticmethod
    async def get_project_metrics(project_id: uuid.UUID) -> Dict:
        """
        Get comprehensive metrics for a project
        """
        query = """
            SELECT 
                COUNT(DISTINCT l.id) as leads_scraped,
                COUNT(DISTINCT el.id) as emails_sent,
                SUM(CASE WHEN el.opened = true THEN 1 ELSE 0 END) as opens,
                SUM(CASE WHEN el.clicked = true THEN 1 ELSE 0 END) as clicks,
                SUM(CASE WHEN el.replied = true THEN 1 ELSE 0 END) as replies,
                SUM(CASE WHEN el.unsubscribed = true THEN 1 ELSE 0 END) as unsubscribes,
                SUM(CASE WHEN el.bounced = true THEN 1 ELSE 0 END) as bounces,
                SUM(CASE WHEN l.status = 'replied' THEN 1 ELSE 0 END) as in_follow_up,
                SUM(CASE WHEN l.status = 'converted' THEN 1 ELSE 0 END) as conversions
            FROM leads l
            LEFT JOIN email_logs el ON l.id = el.lead_id
            WHERE l.project_id = $1
        """
        row = await db.fetchrow(query, project_id)
        
        if not row:
            return {}
        
        metrics = dict(row)
        
        # Null-safe defaults
        for key in ('emails_sent', 'opens', 'clicks', 'replies', 'unsubscribes', 'bounces', 'in_follow_up', 'conversions'):
            if metrics[key] is None:
                metrics[key] = 0

        # Calculate rates
        if metrics['emails_sent'] > 0:
            metrics['open_rate'] = (metrics['opens'] / metrics['emails_sent']) * 100
            metrics['click_rate'] = (metrics['clicks'] / metrics['emails_sent']) * 100
            metrics['bounce_rate'] = (metrics['bounces'] / metrics['emails_sent']) * 100
        else:
            metrics['open_rate'] = 0
            metrics['click_rate'] = 0
            metrics['bounce_rate'] = 0

        # Estimate revenue (assuming $997 per conversion)
        metrics['revenue_est'] = metrics['conversions'] * 997

        return metrics
    
    @staticmethod
    async def get_source_metrics(project_id: uuid.UUID) -> List[Dict]:
        """
        Get metrics broken down by source
        CRITICAL: This must show where users who clicked came from
        """
        query = """
            SELECT 
                el.source_type,
                COUNT(DISTINCT l.id) as total_leads,
                SUM(CASE WHEN el.clicked = true THEN 1 ELSE 0 END) as clicks,
                SUM(CASE WHEN el.opened = true THEN 1 ELSE 0 END) as opens,
                SUM(CASE WHEN el.replied = true THEN 1 ELSE 0 END) as replies,
                SUM(CASE WHEN l.status = 'converted' THEN 1 ELSE 0 END) as conversions
            FROM email_logs el
            JOIN leads l ON el.lead_id = l.id
            WHERE el.project_id = $1
            GROUP BY el.source_type
            ORDER BY clicks DESC
        """
        
        results = await db.fetch(query, project_id)
        
        # Calculate percentages
        total_clicks = sum(r['clicks'] for r in results) if results else 0
        
        metrics = []
        for row in results:
            row_dict = dict(row)
            if total_clicks > 0:
                row_dict['click_percentage'] = (row_dict['clicks'] / total_clicks) * 100
            else:
                row_dict['click_percentage'] = 0
            
            if row_dict['total_leads'] > 0:
                row_dict['open_rate'] = (row_dict['opens'] / row_dict['total_leads']) * 100
                row_dict['click_rate'] = (row_dict['clicks'] / row_dict['total_leads']) * 100
            else:
                row_dict['open_rate'] = 0
                row_dict['click_rate'] = 0
            
            if row_dict['clicks'] > 0:
                row_dict['conversion_rate'] = (row_dict['conversions'] / row_dict['clicks']) * 100
            else:
                row_dict['conversion_rate'] = 0
            
            metrics.append(row_dict)
        
        return metrics
    
    @staticmethod
    async def get_timeline_metrics(project_id: uuid.UUID, days: int = 30) -> List[Dict]:
        """
        Get timeline data for the last N days
        """
        query = """
            SELECT 
                DATE(el.sent_at) as date,
                COUNT(*) as emails_sent,
                SUM(CASE WHEN el.opened = true THEN 1 ELSE 0 END) as opens,
                SUM(CASE WHEN el.clicked = true THEN 1 ELSE 0 END) as clicks,
                SUM(CASE WHEN el.replied = true THEN 1 ELSE 0 END) as replies
            FROM email_logs el
            WHERE el.project_id = $1 
                AND el.sent_at >= NOW() - INTERVAL '{days} days'
            GROUP BY DATE(el.sent_at)
            ORDER BY date DESC
        """
        
        rows = await db.fetch(query, project_id)
        return [dict(row) for row in rows]
    
    @staticmethod
    async def get_global_dashboard() -> Dict:
        """
        Get global dashboard metrics across all projects
        """
        query = """
            SELECT 
                COUNT(DISTINCT p.id) as active_projects,
                COUNT(DISTINCT l.id) as total_leads,
                COUNT(DISTINCT el.id) as total_emails_sent,
                SUM(CASE WHEN el.opened = true THEN 1 ELSE 0 END) as total_opens,
                SUM(CASE WHEN el.clicked = true THEN 1 ELSE 0 END) as total_clicks,
                SUM(CASE WHEN l.status = 'converted' THEN 1 ELSE 0 END) as total_conversions
            FROM projects p
            LEFT JOIN leads l ON p.id = l.project_id
            LEFT JOIN email_logs el ON l.id = el.lead_id
            WHERE p.status = 'active'
        """
        
        row = await db.fetchrow(query)
        metrics = dict(row) if row else {}

        # Add video counts
        video_row = await db.fetchrow("SELECT COUNT(*) as total FROM videos")
        metrics['total_videos'] = video_row['total'] if video_row else 0

        return metrics
