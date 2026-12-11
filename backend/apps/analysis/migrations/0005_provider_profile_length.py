from django.db import migrations, models


class Migration(migrations.Migration):
    """Labels such as "truck_dangerous_goods/balanced/avoid-highways" (45 chars) did not fit in 40."""

    dependencies = [
        ('analysis', '0004_stops'),
    ]

    operations = [
        migrations.AlterField(
            model_name='routeoption',
            name='provider_profile',
            field=models.CharField(max_length=100),
        ),
    ]
