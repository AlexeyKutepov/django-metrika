import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('django_metrika', '0001_squashed_0003_traffic_label'),
    ]

    operations = [
        migrations.CreateModel(
            name='DailyIPCount',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('digest', models.BinaryField(max_length=32)),
                ('count', models.PositiveBigIntegerField(default=1)),
                ('bucket', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='ip_counts', to='django_metrika.dailycount')),
            ],
            options={
                'default_permissions': (),
                'constraints': [models.UniqueConstraint(fields=('bucket', 'digest'), name='metrika_bucket_ip')],
            },
        ),
    ]
