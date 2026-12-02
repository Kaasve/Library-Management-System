from django.db import migrations


def create_legacy_member_table_if_missing(apps, schema_editor):
    """Bootstrap a fresh database without touching an existing member table."""
    connection = schema_editor.connection
    if 'library_members' in connection.introspection.table_names():
        return

    quote = connection.ops.quote_name
    schema_editor.execute(
        f'''CREATE TABLE {quote('library_members')} (
            {quote('id')} INTEGER PRIMARY KEY AUTOINCREMENT,
            {quote('name')} VARCHAR(100),
            {quote('email')} VARCHAR(254),
            {quote('phone')} VARCHAR(15),
            {quote('dob')} DATE,
            {quote('department')} VARCHAR(100),
            {quote('membership')} VARCHAR(50),
            {quote('category')} VARCHAR(100),
            {quote('comments')} TEXT,
            {quote('id_card')} VARCHAR(100),
            {quote('profile_photo')} VARCHAR(100)
        )'''
    )


class Migration(migrations.Migration):
    dependencies = [
        ('djangoapp', '0005_loan_uq_copy_one_open_loan_and_more'),
    ]

    operations = [
        migrations.RunPython(
            create_legacy_member_table_if_missing,
            migrations.RunPython.noop,
        ),
    ]
