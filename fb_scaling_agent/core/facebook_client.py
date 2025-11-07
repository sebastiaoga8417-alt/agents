"""Facebook Marketing API client."""
from facebook_business.api import FacebookAdsApi
from facebook_business.adobjects.adaccount import AdAccount
from facebook_business.adobjects.adset import AdSet
from facebook_business.adobjects.adsinsights import AdsInsights
from typing import Optional, List
from datetime import datetime, timedelta
from .config import settings
from .models import AdSetMetrics, AdSetStatus


class FacebookClient:
    """Client for interacting with Facebook Marketing API."""

    def __init__(self):
        """Initialize Facebook API connection."""
        FacebookAdsApi.init(
            access_token=settings.facebook_access_token,
            app_secret=settings.facebook_app_secret
        )
        self.account = AdAccount(settings.facebook_ad_account_id)

    def get_active_adsets(self) -> List[str]:
        """Fetch all active adsets from the account."""
        try:
            adsets = self.account.get_ad_sets(
                fields=['id', 'name', 'status'],
                params={'effective_status': ['ACTIVE', 'PAUSED']}
            )
            return [adset['id'] for adset in adsets]
        except Exception as e:
            print(f"Error fetching adsets: {e}")
            return []

    def get_adset_metrics(self, adset_id: str, days: int = 7) -> Optional[AdSetMetrics]:
        """Fetch metrics for a specific adset."""
        try:
            adset = AdSet(adset_id)

            # Get basic adset info
            adset_data = adset.api_get(fields=[
                'id',
                'name',
                'campaign_id',
                'status',
                'daily_budget',
            ])

            # Get campaign name
            campaign_name = "Unknown"
            try:
                from facebook_business.adobjects.campaign import Campaign
                campaign = Campaign(adset_data.get('campaign_id', ''))
                campaign_data = campaign.api_get(fields=['name'])
                campaign_name = campaign_data.get('name', 'Unknown')
            except:
                pass

            # Get insights
            insights = adset.get_insights(
                fields=[
                    'spend',
                    'purchase_roas',
                    'conversions',
                    'impressions',
                    'clicks',
                    'ctr',
                    'cpa',
                ],
                params={
                    'time_range': {
                        'since': (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d'),
                        'until': datetime.now().strftime('%Y-%m-%d')
                    },
                    'action_attribution_windows': ['7d_click', '1d_view']
                }
            )

            insight_data = insights[0] if insights else {}

            spend = float(insight_data.get('spend', 0))

            # Calculate revenue from ROAS if available
            roas_data = insight_data.get('purchase_roas', [])
            roas = 0.0
            revenue = 0.0

            if roas_data and len(roas_data) > 0:
                roas = float(roas_data[0].get('value', 0))
                revenue = spend * roas

            # Extract conversions
            conversions_data = insight_data.get('conversions', [])
            conversions = 0
            if conversions_data and len(conversions_data) > 0:
                conversions = int(float(conversions_data[0].get('value', 0)))

            return AdSetMetrics(
                adset_id=adset_id,
                adset_name=adset_data.get('name', 'Unknown'),
                campaign_id=adset_data.get('campaign_id', ''),
                campaign_name=campaign_name,
                status=AdSetStatus(adset_data.get('status', 'ACTIVE')),
                daily_budget=float(adset_data.get('daily_budget', 0)) / 100,  # Convert from cents
                spend=spend,
                revenue=revenue,
                roas=roas,
                cpa=float(insight_data.get('cpa', 0)),
                conversions=conversions,
                impressions=int(insight_data.get('impressions', 0)),
                clicks=int(insight_data.get('clicks', 0)),
                ctr=float(insight_data.get('ctr', 0)),
            )

        except Exception as e:
            print(f"Error fetching metrics for adset {adset_id}: {e}")
            return None

    def update_adset_budget(self, adset_id: str, new_budget: float) -> bool:
        """Update the daily budget for an adset."""
        try:
            adset = AdSet(adset_id)
            adset.api_update(params={
                'daily_budget': int(new_budget * 100)  # Convert to cents
            })
            return True
        except Exception as e:
            print(f"Error updating budget for adset {adset_id}: {e}")
            return False

    def pause_adset(self, adset_id: str) -> bool:
        """Pause an adset."""
        try:
            adset = AdSet(adset_id)
            adset.api_update(params={
                'status': AdSet.Status.paused
            })
            return True
        except Exception as e:
            print(f"Error pausing adset {adset_id}: {e}")
            return False

    def activate_adset(self, adset_id: str) -> bool:
        """Activate an adset."""
        try:
            adset = AdSet(adset_id)
            adset.api_update(params={
                'status': AdSet.Status.active
            })
            return True
        except Exception as e:
            print(f"Error activating adset {adset_id}: {e}")
            return False
