CREATE TABLE IF NOT EXISTS role_avatars (
    id SERIAL PRIMARY KEY,
    role_key VARCHAR(64) UNIQUE NOT NULL,
    role_name_fa VARCHAR(100) NOT NULL,
    team VARCHAR(20) NOT NULL,
    scenario_tag VARCHAR(40) NOT NULL,
    avatar_url TEXT NOT NULL
);

INSERT INTO role_avatars (role_key, role_name_fa, team, scenario_tag, avatar_url) VALUES
('bazpors', 'بازپرس', 'شهروند', 'syndicate_10', '/avatars/roles/bazpors.png'),
('ruyintan', 'رویین‌تن', 'شهروند', 'syndicate_10', '/avatars/roles/ruyintan.png'),
('shahrvand', 'شهروند ساده', 'شهروند', 'syndicate_10', '/avatars/roles/shahrvand.png'),
('mohaghegh', 'محقق', 'شهروند', 'syndicate_10', '/avatars/roles/mohaghegh.png'),
('pezeshk', 'پزشک', 'شهروند', 'syndicate_10', '/avatars/roles/pezeshk.png'),
('karagah', 'کارآگاه', 'شهروند', 'syndicate_10', '/avatars/roles/karagah.png'),
('nano', 'نانو', 'مافیا', 'syndicate_10', '/avatars/roles/nano.png'),
('shayad', 'شیاد', 'مافیا', 'syndicate_10', '/avatars/roles/shayad.png'),
('padarkhande', 'پدرخوانده', 'مافیا', 'syndicate_10', '/avatars/roles/padarkhande.png'),
('karagah_s9', 'کارآگاه (تکاور)', 'شهروند', 'guard_sniper_9', '/avatars/roles/karagah_s9.png'),
('tofangdar', 'تفنگدار', 'شهروند', 'guard_sniper_9', '/avatars/roles/tofangdar.png'),
('negahban', 'نگه‌بان', 'شهروند', 'guard_sniper_9', '/avatars/roles/negahban.png'),
('pezeshk_s9', 'پزشک (تکاور)', 'شهروند', 'guard_sniper_9', '/avatars/roles/pezeshk_s9.png'),
('takavar', 'تکاور', 'شهروند', 'guard_sniper_9', '/avatars/roles/takavar.png'),
('shahrvand_s9', 'شهروند ساده (تکاور)', 'شهروند', 'guard_sniper_9', '/avatars/roles/shahrvand_s9.png'),
('gerogangir', 'گروگان‌گیر', 'مافیا', 'guard_sniper_9', '/avatars/roles/gerogangir.png'),
('nato', 'ناتو', 'مافیا', 'guard_sniper_9', '/avatars/roles/nato.png'),
('padarkhande_s9', 'پدرخوانده (تکاور)', 'مافیا', 'guard_sniper_9', '/avatars/roles/padarkhande_s9.png')
ON CONFLICT (role_key) DO UPDATE SET avatar_url = EXCLUDED.avatar_url;
