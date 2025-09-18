from django.core.management.base import BaseCommand
from inventory.models import Device

class Command(BaseCommand):
  def handle(self,*a,**k):
    Device.objects.get_or_create(hostname="sw-core-1", defaults={"ip":"10.0.0.11","platform":"ios-xe","site":"HQ"})
    ...