import uuid

from django.db import migrations


def generate_checkout_tokens(apps, schema_editor):
    Order = apps.get_model('store', 'Order')

    for order in Order.objects.filter(checkout_token__isnull=True).iterator():
        order.checkout_token = uuid.uuid4()
        order.save(update_fields=['checkout_token'])


class Migration(migrations.Migration):

    dependencies = [
        ('store', '0006_order_checkout_token'),
    ]

    operations = [
        migrations.RunPython(
            generate_checkout_tokens,
            migrations.RunPython.noop
        ),
    ]