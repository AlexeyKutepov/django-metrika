from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('django_metrika', '0002_alter_dailycount_options'),
    ]

    operations = [
        migrations.AlterModelOptions(
            name='dailycount',
            options={'default_permissions': ('view',), 'verbose_name': 'Traffic', 'verbose_name_plural': 'Traffic'},
        ),
    ]
