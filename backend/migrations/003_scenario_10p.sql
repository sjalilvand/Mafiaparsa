INSERT INTO scenarios (name, description, min_players, max_players, roles_json)
SELECT
  'سندیکای ۱۰ نفره (تصویر)',
  'شامل بازپرس، رویین‌تن، محقق، پزشک، کارآگاه، نانو، شیاد، پدرخوانده و ۲ شهروند ساده',
  10,
  10,
  '{"godfather":1,"shayad":1,"nano":1,"detective":1,"doctor":1,"investigator":1,"researcher":1,"bulletproof":1,"citizen":2}'::jsonb
WHERE NOT EXISTS (SELECT 1 FROM scenarios WHERE name = 'سندیکای ۱۰ نفره (تصویر)');
