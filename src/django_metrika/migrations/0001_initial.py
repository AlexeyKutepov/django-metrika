from django.db import migrations, models


class Migration(migrations.Migration):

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
            },
        ),
    ]
