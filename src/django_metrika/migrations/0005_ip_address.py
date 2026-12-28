from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('django_metrika', '0004_daily_ip_count'),
    ]

    operations = [
        migrations.AddField(
            model_name='dailyipcount',
            name='address',
            field=models.GenericIPAddressField(blank=True, editable=False, null=True),
        ),
    ]
