import { useEffect, useMemo, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { api, type Level, type Profile as P } from '../../api';
import { useAuth } from '../../auth';
import { Chips } from '../../components/Chips';
import { label, useI18n, tr } from '../../i18n';
import { Avatar, PageSkeleton, ProgressRing, useToast } from '../../components/ui';
import PortfolioEditor from '../../components/PortfolioEditor';
import { CareerSection, ClipsSection, EducationEditor, ExperienceEditor, PersonalSection, PrefillCard } from '../../components/ProfileExtras';
import { Camera, ChevronRight, IdCard, Video } from 'lucide-react';
import { Link } from 'react-router-dom';
import { resizeImage, serverUrl } from '../../api';
import SearchPicker, { titleOptions } from '../../components/SearchPicker';

// Screen C3: skill tags. Takes under a minute.
export default function Profile() {
  const { catalog, refresh } = useAuth();
  const { t } = useI18n();
  const nav = useNavigate();
  const [params] = useSearchParams();
  const welcome = params.get('welcome');
  const [p, setP] = useState<P | null>(null);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState('');
  const toast = useToast();
  useEffect(() => {
    api<P>('/candidate/profile').then(setP);
  }, []);

  const roleSkills = useMemo(() => {
    if (!catalog || !p) return [];
    const ids = new Set(catalog.roles.filter((r) => p.role_ids.includes(r.id)).flatMap((r) => r.skill_ids));
    p.skill_ids.forEach((id) => ids.add(id));
    return catalog.skills.filter((s) => ids.has(s.id));
  }, [catalog, p]);
  const isCasting = !!catalog?.roles.some((r) => r.is_casting && p?.role_ids.includes(r.id));

  if (!catalog || !p) return <PageSkeleton />;
  const set = (patch: Partial<P>) => {
    setSaved(false);
    setP({ ...p, ...patch });
  };
  const langLevel = (code: string) => p.languages.find((l) => l.code === code)?.level;
  const setLang = (id: number, code: string, level: Level | '') => {
    const rest = p.languages.filter((l) => l.code !== code);
    set({ languages: level ? [...rest, { language_id: id, code, level, heard: false }] : rest });
  };

  const save = async () => {
    setError('');
    try {
      const out = await api<P>('/candidate/profile', {
        role_ids: p.role_ids, skill_ids: p.skill_ids, area_id: p.area_id, availability: p.availability,
        experience: p.experience, pay_min: p.pay_min, pay_max: p.pay_max, pay_period: p.pay_period,
        start_date: p.start_date, languages: p.languages.map((l) => ({ language_id: l.language_id, level: l.level })),
        casting: isCasting ? p.casting : undefined, consent: true, headline: p.headline || '',
        career_level: p.career_level || null, years_experience: p.years_experience ?? null, job_titles: p.job_titles || [],
        category_ids: p.category_ids || [], job_types: p.job_types || [], workplace: p.workplace || 'any',
        job_status: p.job_status || 'active', education_level: p.education_level || null,
        experiences: (p.experiences || []).map((e) => ({ id: e.id, title: e.title, company: e.company, category_id: e.category_id,
          date_start: e.date_start, date_end: e.date_end, is_current: e.is_current, summary: e.summary, video_id: e.video?.id || e.video_id })),
        educations: (p.educations || []).map((e) => ({ id: e.id, level: e.level, school: e.school, field: e.field, year: e.year })),
        birth_year: p.birth_year ?? null, nationality_id: p.nationality_id ?? null, military_status: p.military_status || null,
        driving_licence: !!p.driving_licence, has_car: !!p.has_car, hide_pay: !!p.hide_pay,
      }, 'PUT');
      setP(out);
      setSaved(true);
      toast(t('saved'));
      await refresh();
      if (welcome) nav(`/me/vesume/new?role=${out.role_ids[0] || ''}`);
    } catch (e: any) {
      setError(e.message);
    }
  };

  return (
    <div className="page narrow-page">
      <h1 className="page-title">{t('my_profile')}</h1>
      {!welcome && (
        <>
          <div className="card profile-card" id="photo">
            <label className="photo-pick" title={t('change_photo')}>
              <Avatar name={p.name} src={serverUrl(p.photo_url || null)} size={84} />
              <span className="photo-cam"><Camera size={16} /></span>
              <input type="file" accept="image/*" hidden onChange={async (e) => {
                const f = e.target.files?.[0];
                if (!f) return;
                try {
                  const out = await api<P>('/candidate/profile', { photo: await resizeImage(f, 720) }, 'PUT');
                  setP({ ...p, photo_url: out.photo_url ? out.photo_url + '?v=' + Date.now() : null, completeness: out.completeness });
                  toast(t('photo_saved'));
                  refresh();
                } catch (err: any) {
                  toast(err.message, 'bad');
                }
              }} />
            </label>
            <div className="profile-card-main">
              <strong className="profile-name">{p.name}</strong>
              <input className="headline-input" value={p.headline || ''} maxLength={120} placeholder={t('headline_ph')}
                onChange={(e) => set({ headline: e.target.value })} />
            </div>
            {p.completeness && <ProgressRing value={p.completeness.score} size={56} stroke={6} />}
          </div>
          <div className="list-card">
            <Link className="list-row" to="/me/vesumes">
              <span className="row-icon brand"><Video size={19} /></span>
              <span className="row-main"><span className="row-title">{t('my_vesumes')}</span></span>
              <ChevronRight size={18} className="chev" />
            </Link>
            <Link className="list-row" to={`/card/${p.skill_card_slug}`}>
              <span className="row-icon violet"><IdCard size={19} /></span>
              <span className="row-main"><span className="row-title">{t('skill_card')}</span><span className="row-sub">{t('skill_card_sub')}</span></span>
              <ChevronRight size={18} className="chev" />
            </Link>
          </div>
          <PrefillCard p={p} set={set} />
        </>
      )}
      <section>
        <h4>{t('pick_role')}</h4>
        <SearchPicker multiple name="roles" title={t('pick_role')} options={titleOptions(catalog)} categories={catalog.categories}
          value={p.role_ids} onChange={(v) => set({ role_ids: v as number[] })} />
      </section>
      {roleSkills.length > 0 && (
        <section>
          <h4>{t('skills')}</h4>
          <Chips options={roleSkills} value={p.skill_ids} onChange={(v) => set({ skill_ids: v as number[] })} />
        </section>
      )}
      <section>
        <h4>{t('languages')}</h4>
        {catalog.languages.slice(0, 6).map((l) => (
          <div className="lang-row" key={l.id}>
            <span>{l.name}</span>
            <Chips
              multiple={false}
              options={catalog.levels.map((lv) => ({ id: lv, name: label(lv) }))}
              value={langLevel(l.code) ? [langLevel(l.code)!] : []}
              onChange={(v) => setLang(l.id, l.code, (v[0] as Level) || '')}
            />
          </div>
        ))}
      </section>
      <CareerSection p={p} set={set} catalog={catalog} />
      <section className="two-col">
        <label>
          {t('area')}
          <select value={p.area_id || ''} onChange={(e) => set({ area_id: +e.target.value || null })}>
            <option value="">—</option>
            {catalog.areas.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
          </select>
        </label>
        <label>
          {t('availability')}
          <select value={p.availability || ''} onChange={(e) => set({ availability: e.target.value || null })}>
            <option value="">—</option>
            {catalog.availability.map((a) => <option key={a} value={a}>{label(a)}</option>)}
          </select>
        </label>
        <label>
          {tr('start_date')}
          <input type="date" value={p.start_date || ''} onChange={(e) => set({ start_date: e.target.value || null })} />
        </label>
      </section>
      <section>
        <h4>{t('expected_pay')} <span className="muted small">{tr('only_employers_see')}</span></h4>
        <div className="row">
          <input type="number" min={0} placeholder={tr('from')} value={p.pay_min || ''} onChange={(e) => set({ pay_min: +e.target.value })} />
          <input type="number" min={0} placeholder={tr('to')} value={p.pay_max || ''} onChange={(e) => set({ pay_max: +e.target.value })} />
          <select value={p.pay_period} onChange={(e) => set({ pay_period: e.target.value })}>
            {catalog.pay_periods.map((x) => <option key={x} value={x}>{label(x)}</option>)}
          </select>
        </div>
        <label className="check"><input type="checkbox" checked={!!p.hide_pay} onChange={(e) => set({ hide_pay: e.target.checked })} /> {t('hide_pay')}</label>
      </section>
      <ExperienceEditor items={p.experiences || []} onChange={(x) => set({ experiences: x })} />
      <EducationEditor items={p.educations || []} onChange={(x) => set({ educations: x })} catalog={catalog} />
      {!welcome && <ClipsSection p={p} catalog={catalog} />}
      {!welcome && <PersonalSection p={p} set={set} catalog={catalog} />}
      {!welcome && (
        <section id="portfolio">
          <h4>{t('portfolio')} <span className="muted small">{t('portfolio_note')}</span></h4>
          <PortfolioEditor items={p.portfolio || []} onChange={(x) => setP({ ...p, portfolio: x })} />
        </section>
      )}
      {isCasting && (
        <section>
          <h4>{tr('casting_details')} <span className="muted small">{tr('casting_note')}</span></h4>
          <div className="two-col">
            <label>{tr('gender_casting')}
              <select value={p.casting.gender || ''} onChange={(e) => set({ casting: { ...p.casting, gender: e.target.value || null } })}>
                <option value="">—</option><option value="female">{tr('female')}</option><option value="male">{tr('male')}</option>
              </select>
            </label>
            <label>{tr('height_cm')}<input type="number" value={p.casting.height_cm || ''} onChange={(e) => set({ casting: { ...p.casting, height_cm: +e.target.value } })} /></label>
            <label>{tr('playing_age_from')}<input type="number" value={p.casting.playing_age_min || ''} onChange={(e) => set({ casting: { ...p.casting, playing_age_min: +e.target.value } })} /></label>
            <label>{tr('playing_age_to')}<input type="number" value={p.casting.playing_age_max || ''} onChange={(e) => set({ casting: { ...p.casting, playing_age_max: +e.target.value } })} /></label>
            <label>{tr('accents')}<input value={p.casting.accents || ''} onChange={(e) => set({ casting: { ...p.casting, accents: e.target.value } })} /></label>
            <label>{tr('look')}<input value={p.casting.look || ''} onChange={(e) => set({ casting: { ...p.casting, look: e.target.value } })} /></label>
          </div>
        </section>
      )}
      <button className="btn primary block sticky-save" onClick={save}>{welcome ? t('next') : t('save')}</button>
      {saved && <p className="success">✓ {t('saved')}</p>}
      {error && <p className="error">{error}</p>}
    </div>
  );
}
