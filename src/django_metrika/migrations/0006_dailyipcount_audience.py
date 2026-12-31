from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('django_metrika', '0005_ip_address'),
    ]

    operations = [
        migrations.AddField(
            model_name='dailyipcount',
            name='audience',
            field=models.PositiveSmallIntegerField(default=0, editable=False),
        ),
    ]
