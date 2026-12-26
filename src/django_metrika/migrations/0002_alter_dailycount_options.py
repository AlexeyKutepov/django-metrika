from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('django_metrika', '0001_initial'),
    ]

    operations = [
        migrations.AlterModelOptions(
            name='dailycount',
            options={'default_permissions': ('view',), 'verbose_name_plural': 'Response statistics'},
        ),
    ]
