-- بازی اول پیوست (کارت‌های sheet9): «تفنگدار و نگهبان (۹ نفره)»
-- منطبق با اسکیمای واقعی: scenarios + scenario_versions + scenario_roles.
-- اجرای این فایل لازم نیست: seed.py همین سناریو را idempotent می‌سازد؛
-- این نسخه برای اجرای دستی با psql نگه داشته شده است.
DO $$
DECLARE v_scenario_id INT; v_version_id INT; v_role_id INT; v_data RECORD;
BEGIN
  IF EXISTS (SELECT 1 FROM scenarios WHERE code = 'sniper_guard_9p') THEN
    RETURN;
  END IF;
  INSERT INTO scenarios (name, code, description, min_players, max_players, is_published)
  VALUES ('تفنگدار و نگهبان (۹ نفره)', 'sniper_guard_9p',
          'بازی اول پیوست: کارآگاه، تفنگدار (۲ گلوله)، نگهبان، پزشک، ناکاور و شهروند در برابر پدرخوانده، گروگان‌گیر و ناتو.',
          9, 9, TRUE)
  RETURNING id INTO v_scenario_id;
  INSERT INTO scenario_versions (scenario_id, version, config, is_active)
  VALUES (v_scenario_id, 1,
          '{"tie_rule":"no_execution","reveal_role_on_death":true,"reveal_role_on_exec":true,"sniper_bullets":2}'::jsonb,
          TRUE)
  RETURNING id INTO v_version_id;
  UPDATE scenarios SET current_version_id = v_version_id WHERE id = v_scenario_id;
  FOR v_data IN SELECT * FROM (VALUES
    ('godfather', 1), ('hostage_taker', 1), ('nano', 1), ('sniper', 1),
    ('guard', 1), ('doctor', 1), ('detective', 1), ('nakaver', 1), ('citizen', 1)
  ) AS t(code, cnt)
  LOOP
    SELECT id INTO v_role_id FROM roles WHERE code = v_data.code;
    INSERT INTO scenario_roles (scenario_version_id, role_id, count)
    VALUES (v_version_id, v_role_id, v_data.cnt);
  END LOOP;
END $$;
