INSERT INTO scenarios (name, description, min_players, max_players, roles_json)
SELECT
  'نگهبان و تکاور (۹ نفره)',
  'شامل پزشک، نگه‌بان، تفنگدار، کارآگاه، تکاور، شهروند ساده، گروگان‌گیر، ناتو و پدرخوانده',
  9,
  9,
  '{"godfather":1,"nato":1,"hostage_taker":1,"doctor":1,"guard":1,"gunsmith":1,"detective":1,"vigilante":1,"citizen":1}'::jsonb
WHERE NOT EXISTS (SELECT 1 FROM scenarios WHERE name = 'نگهبان و تکاور (۹ نفره)');
