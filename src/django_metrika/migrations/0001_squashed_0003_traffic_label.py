from django.db import migrations, models


class Migration(migrations.Migration):

    replaces = [('django_metrika', '0001_initial'), ('django_metrika', '0002_alter_dailycount_options'), ('django_metrika', '0003_traffic_label')]

    initial = True

    dependencies = [
    ]

    operations = [
        migrations.CreateModel(
            name='DailyCount',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('day', models.DateField()),
                ('route', models.CharField(max_length=255)),
                ('method', models.CharField(max_length=32)),
                ('status', models.PositiveSmallIntegerField()),
                ('content_type', models.CharField(max_length=127)),
                ('count', models.PositiveBigIntegerField(default=1)),
            ],
            options={
                'default_permissions': ('view',),
                'constraints': [models.UniqueConstraint(fields=('day', 'route', 'method', 'status', 'content_type'), name='metrika_daily_key')],
                'verbose_name_plural': 'Traffic',
                'verbose_name': 'Traffic',
            },
        ),
    ]
