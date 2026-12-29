<script lang="ts">
  import { onMount, tick } from 'svelte';
  type Post = {
    id: number;
    content: string;
    status: string;
    publish_at: string | null;
    image_url: string | null;
    image_id: string | null;
  };
  type Attempt = {
    id: number;
    mode: string;
    outcome: string;
    started_at: string;
    error: string | null;
    remote_id: string | null;
  };
  type LinkedInStatus = {
    connected: boolean;
    configured: boolean;
    name?: string;
    expires_at?: string;
    expiring?: boolean;
    expired?: boolean;
  };
  type Item = {
    content: string;
    publish_at: string;
    image_url?: string | null;
  };
  let authenticated = $state(false),
    loading = $state(true),
    csrf = $state(''),
    username = $state(''),
    password = $state(''),
    error = $state(''),
    notice = $state('');
  let posts: Post[] = $state([]),
    content = $state(''),
    date = $state(''),
    imageUrl = $state(''),
    imageId = $state<string | null>(null),
    editing = $state<number | null>(null);
  let linkedin: LinkedInStatus = $state({
    connected: false,
    configured: false,
  });
  let selected: number[] = $state([]),
    attempts: Attempt[] = $state([]),
    historyPost: number | null = $state(null);
  const labels: Record<string, string> = {
    draft: 'Brouillon',
    approved: 'Approuvé',
    publishing: 'En cours',
    published: 'Publié',
    cancelled: 'Annulé',
    failed: 'Échec',
  };
  let view = $state<'dashboard' | 'calendar' | 'import' | 'linkedin'>(
      'dashboard',
    ),
    preview: Item[] | null = $state(null),
    month = $state(new Date().getMonth()),
    year = $state(new Date().getFullYear());
  const paris = new Intl.DateTimeFormat('fr-CA', {
    timeZone: 'Europe/Paris',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  });
  function parisInput(iso: string) {
    const parts = Object.fromEntries(
      paris.formatToParts(new Date(iso)).map((p) => [p.type, p.value]),
    );
    return `${parts.year}-${parts.month}-${parts.day}T${parts.hour}:${parts.minute}`;
  }
  function toUtc(value: string) {
    if (!value) return null;
    // Paris has offsets +01:00 and +02:00. Reject gaps and ambiguous local times.
    const base = Date.parse(value + ':00Z');
    const candidates = [60, 120]
      .map((offset) => new Date(base - offset * 60000))
      .filter((d) => parisInput(d.toISOString()) === value);
    if (candidates.length !== 1)
      throw new Error(
        'Cette heure à Paris est inexistante ou ambiguë (changement d’heure). Choisissez une autre heure.',
      );
    return candidates[0].toISOString();
  }
  async function api(path: string, options: RequestInit = {}) {
    const headers = new Headers(options.headers);
    if (options.method && options.method !== 'GET') {
      if (!(options.body instanceof FormData))
        headers.set('Content-Type', 'application/json');
      if (csrf) headers.set('X-CSRF-Token', csrf);
    }
    const r = await fetch('/api' + path, { ...options, headers });
    if (!r.ok) {
      let detail = '';
      try {
        const body = await r.json();
        detail =
          typeof body.detail === 'string'
            ? body.detail
            : 'Données invalides : vérifiez le contenu et les dates avec fuseau.';
      } catch {
        detail = 'Erreur de communication.';
      }
      throw new Error(detail);
    }
    return r.json();
  }
  async function refresh() {
    posts = await api('/posts');
    linkedin = await api('/linkedin/status');
    selected = [];
  }
  async function transition(action: 'approve' | 'cancel', ids: number[]) {
    if (!ids.length) return;
    const msg =
      action === 'approve'
        ? `Approuver ${ids.length} publication(s) ? Elles seront éligibles à leur échéance si la publication réelle est activée.`
        : `Annuler ${ids.length} publication(s) ?`;
    if (!confirm(msg)) return;
    try {
      error = '';
      await api(`/posts/${action}`, {
        method: 'POST',
        body: JSON.stringify({ ids }),
      });
      await refresh();
      notice =
        action === 'approve'
          ? 'Publication(s) approuvée(s).'
          : 'Publication(s) annulée(s).';
    } catch (e) {
      error = (e as Error).message;
    }
  }
  function selectPost(id: number, checked: boolean) {
    selected = checked
      ? [...selected, id]
      : selected.filter((item) => item !== id);
  }
  async function showHistory(id: number) {
    try {
      attempts = await api(`/posts/${id}/attempts`);
      historyPost = id;
    } catch (e) {
      error = (e as Error).message;
    }
  }
  async function connectLinkedin() {
    try {
      const result = await api('/linkedin/connect', { method: 'POST' });
      window.location.assign(result.url);
    } catch (e) {
      error = (e as Error).message;
    }
  }
  async function disconnectLinkedin() {
    try {
      await api('/linkedin/disconnect', { method: 'POST' });
      await refresh();
      notice = 'Compte déconnecté de 404Relay.';
    } catch (e) {
      error = (e as Error).message;
    }
  }
  async function uploadImage(event: Event) {
    const file = (event.currentTarget as HTMLInputElement).files?.[0];
    if (!file) return;
    try {
      const data = new FormData();
      data.append('file', file);
      const image = await api('/images', { method: 'POST', body: data });
      imageId = image.id;
      notice = 'Image enregistrée localement.';
    } catch (e) {
      error = (e as Error).message;
    }
  }
  async function sendImage() {
    if (!imageId) return;
    try {
      await api(`/images/${imageId}/linkedin`, { method: 'POST' });
      notice =
        'Image envoyée à LinkedIn. Son traitement ne peut pas être vérifié avec les permissions actuelles.';
    } catch (e) {
      error = (e as Error).message;
    }
  }
  async function init() {
    const outcome = new URLSearchParams(location.search).get('linkedin');
    if (outcome) {
      history.replaceState({}, '', location.pathname);
      if (outcome === 'connected') notice = 'Compte LinkedIn connecté.';
      else error = 'La connexion LinkedIn a échoué ou a été annulée.';
    }
    try {
      const s = await api('/auth/session');
      csrf = s.csrf_token;
      authenticated = true;
      await refresh();
    } catch {
      authenticated = false;
    } finally {
      loading = false;
    }
  }
  async function login() {
    try {
      error = '';
      const s = await api('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ username, password }),
      });
      csrf = s.csrf_token;
      password = '';
      authenticated = true;
      await refresh();
    } catch (e) {
      error = (e as Error).message;
    }
  }
  async function logout() {
    try {
      await api('/auth/logout', { method: 'POST' });
      authenticated = false;
      csrf = '';
      posts = [];
      clear();
      preview = null;
      notice = '';
      error = '';
      filter = '';
      view = 'dashboard';
      historyPost = null;
    } catch (e) {
      error = (e as Error).message;
    }
  }
  function clear() {
    content = '';
    date = '';
    imageUrl = '';
    imageId = null;
    editing = null;
  }
  function edit(p: Post) {
    editing = p.id;
    content = p.content;
    date = p.publish_at ? parisInput(p.publish_at) : '';
    imageUrl = p.image_url ?? '';
    imageId = p.image_id;
    view = 'dashboard';
    window.scrollTo(0, 0);
  }
  async function save() {
    try {
      error = '';
      notice = '';
      const payload = {
        content,
        publish_at: toUtc(date),
        image_url: imageUrl || null,
        image_id: imageId,
      };
      await api(editing ? `/posts/${editing}` : '/posts', {
        method: editing ? 'PUT' : 'POST',
        body: JSON.stringify(payload),
      });
      clear();
      filter = '';
      await refresh();
      notice = 'Brouillon enregistré.';
    } catch (e) {
      error = (e as Error).message;
    }
  }
  async function fileChange(event: Event) {
    preview = null;
    error = '';
    const file = (event.currentTarget as HTMLInputElement).files?.[0];
    if (!file) return;
    if (file.size > 1_000_000) {
      error = 'Le fichier dépasse 1 Mo.';
      return;
    }
    try {
      const parsed = JSON.parse(await file.text());
      const items = Array.isArray(parsed) ? parsed : parsed.posts;
      if (!Array.isArray(items))
        throw new Error('Le JSON doit contenir un tableau de publications.');
      const result = await api('/import/preview', {
        method: 'POST',
        body: JSON.stringify({ posts: items }),
      });
      preview = result.posts;
      notice =
        'Aucune publication enregistrée : vérifiez l’aperçu avant confirmation.';
    } catch (e) {
      error = (e as Error).message || 'JSON invalide.';
    }
  }
  async function confirmImport() {
    try {
      await api('/import', {
        method: 'POST',
        body: JSON.stringify({ posts: preview }),
      });
      notice = `${preview?.length} brouillon(s) importé(s).`;
      preview = null;
      await refresh();
    } catch (e) {
      error = (e as Error).message;
    }
  }
  async function exportPosts() {
    try {
      const result = await api('/export');
      const blob = new Blob([JSON.stringify(result.posts, null, 2)], {
        type: 'application/json',
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = '404relay-publications.json';
      a.click();
      URL.revokeObjectURL(url);
      notice = `Export terminé. ${result.omitted_undated} brouillon(s) sans date exclus.`;
    } catch (e) {
      error = (e as Error).message;
    }
  }
  function moveMonth(delta: number) {
    const d = new Date(year, month + delta, 1);
    year = d.getFullYear();
    month = d.getMonth();
  }
  let days = $derived.by(() => {
    const count = new Date(year, month + 1, 0).getDate();
    const start = (new Date(year, month, 1).getDay() + 6) % 7;
    return [
      ...Array(start).fill(0),
      ...Array.from({ length: count }, (_, i) => i + 1),
    ];
  });
  function postsForDay(day: number) {
    const key = `${year}-${String(month + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
    return posts.filter(
      (p) => p.publish_at && parisInput(p.publish_at).slice(0, 10) === key,
    );
  }
  let agenda = $derived(
    days
      .filter(Boolean)
      .flatMap(postsForDay)
      .sort((a, b) => Date.parse(a.publish_at!) - Date.parse(b.publish_at!)),
  );

  async function openPost(post: Post) {
    if (post.status === 'draft') return edit(post);
    view = 'dashboard';
    filter = '';
    await showHistory(post.id);
    await tick();
    document
      .getElementById('post-' + post.id)
      ?.scrollIntoView({ block: 'center' });
  }

  function pretty(iso: string) {
    return new Intl.DateTimeFormat('fr-FR', {
      timeZone: 'Europe/Paris',
      dateStyle: 'medium',
      timeStyle: 'short',
    }).format(new Date(iso));
  }

  import Coast from './Coast.svelte';
  import ArrowRight from '@lucide/svelte/icons/arrow-right';
  import UserRound from '@lucide/svelte/icons/user-round';
  import LockKeyhole from '@lucide/svelte/icons/lock-keyhole';
  import Eye from '@lucide/svelte/icons/eye';
  import EyeOff from '@lucide/svelte/icons/eye-off';
  import ShieldCheck from '@lucide/svelte/icons/shield-check';
  import LayoutDashboard from '@lucide/svelte/icons/layout-dashboard';
  import CalendarDays from '@lucide/svelte/icons/calendar-days';
  import ArrowLeftRight from '@lucide/svelte/icons/arrow-left-right';
  import LogOut from '@lucide/svelte/icons/log-out';
  import PenLine from '@lucide/svelte/icons/pen-line';
  import Files from '@lucide/svelte/icons/files';
  import Clock3 from '@lucide/svelte/icons/clock-3';
  import ImagePlus from '@lucide/svelte/icons/image-plus';
  import Link2 from '@lucide/svelte/icons/link-2';
  import Download from '@lucide/svelte/icons/download';
  import Upload from '@lucide/svelte/icons/upload';
  import X from '@lucide/svelte/icons/x';
  import ChevronLeft from '@lucide/svelte/icons/chevron-left';
  import ChevronRight from '@lucide/svelte/icons/chevron-right';
  import Save from '@lucide/svelte/icons/save';
  import Inbox from '@lucide/svelte/icons/inbox';
  let visible = $state(false),
    pending = $state(false),
    filter = $state('');
  let filtered = $derived(
    posts.filter((post) => !filter || post.status === filter),
  );
  const nav = [
    { id: 'dashboard', label: 'Tableau de bord', icon: LayoutDashboard },
    { id: 'calendar', label: 'Calendrier', icon: CalendarDays },
    { id: 'import', label: 'Import / export', icon: ArrowLeftRight },
    { id: 'linkedin', label: 'Compte LinkedIn', icon: null },
  ] as const;
  onMount(init);
</script>

<svelte:head>
  <title
    >{authenticated ? nav.find((item) => item.id === view)?.label : 'Connexion'} ·
    404Relay</title
  ><link rel="icon" href="/mark.svg" />
</svelte:head>
{#snippet brand()}
  <div class="brand">
    <img src="/mark.svg" alt="" width="39" height="39" />404Relay<span>.</span>
  </div>
{/snippet}
{#if loading}<div class="grid min-h-screen place-items-center">
    {@render brand()}
  </div>
{:else if !authenticated}
  <main class="login">
    <section class="signin">
      {@render brand()}
      <form
        onsubmit={async (e) => {
          e.preventDefault();
          if (pending) return;
          pending = true;
          try {
            await login();
          } finally {
            pending = false;
          }
        }}
      >
        <h1>Connexion</h1>
        <p>Accédez à votre espace de publication LinkedIn.</p>
        {#if error}<div role="alert" class="alert mt-5">{error}</div>{/if}
        <label for="username">Identifiant</label>
        <div class="control">
          <UserRound /><input
            id="username"
            required
            autocomplete="username"
            placeholder="Votre identifiant"
            bind:value={username}
          />
        </div>
        <label for="password">Mot de passe</label>
        <div class="control">
          <LockKeyhole /><input
            id="password"
            required
            type={visible ? 'text' : 'password'}
            autocomplete="current-password"
            placeholder="Votre mot de passe"
            bind:value={password}
          /><button
            type="button"
            aria-label={(visible ? 'Masquer' : 'Afficher') + ' le mot de passe'}
            onclick={() => (visible = !visible)}
          >
            {#if visible}<EyeOff />{:else}<Eye />{/if}
          </button>
        </div>
        <button class="button" disabled={pending}>
          {pending ? 'Connexion en cours…' : 'Se connecter'}
          <ArrowRight />
        </button>
      </form>
      <footer>
        <span>© {new Date().getFullYear()} 404Relay</span><span>
          <ShieldCheck size={16} /> Espace privé
        </span>
      </footer>
    </section>
    <div class="coast">
      <Coast />
      <div class="caption">
        <div class="kicker">404Relay</div>
        <p>Votre présence LinkedIn,<br />à votre rythme.</p>
      </div>
    </div>
  </main>
{:else}
  <div class="workspace">
    <aside>
      {@render brand()}
      <nav>
        {#each nav as item}<button
            class={{ active: view === item.id }}
            aria-current={view === item.id ? 'page' : undefined}
            onclick={() => {
              view = item.id;
              error = '';
              notice = '';
            }}
          >
            {#if item.icon}<item.icon />{:else}<span class="in">
                in
              </span>{/if}{item.label}
          </button>{/each}
      </nav>
      <button class="logout" onclick={logout}><LogOut /> Se déconnecter</button>
    </aside>
    <main class="desk">
      <header>
        <span>Espace personnel</span><span>
          <Clock3 size={15} /> Europe/Paris
        </span>
      </header>
      {#if error || notice}<div
          class={['alert', { success: !error }]}
          role={error ? 'alert' : 'status'}
        >
          {error || notice}<button
            aria-label="Fermer"
            onclick={() => {
              error = '';
              notice = '';
            }}
          >
            <X size={17} />
          </button>
        </div>{/if}
      {#if view === 'dashboard'}
        <h1>Tableau de bord</h1>
        <p class="subtitle">Préparez et suivez vos publications LinkedIn.</p>
        <div class="stats">
          {#each [['draft', 'Brouillons'], ['approved', 'Approuvées'], ['published', 'Publiées']] as [status, title]}
            <button
              class={{ chosen: filter === status }}
              aria-pressed={filter === status}
              onclick={() => (filter = filter === status ? '' : status)}
            >
              <span class={'badge ' + status}>{title}</span><strong>
                {posts.filter((p) => p.status === status).length}
              </strong>
            </button>
          {/each}
        </div>
        <div class="panels">
          <section class="card">
            <h2>
              <PenLine />{editing
                ? 'Modifier le brouillon'
                : 'Créer un brouillon'}
            </h2>
            <form
              onsubmit={(e) => {
                e.preventDefault();
                save();
              }}
            >
              <label class="block mt-5 text-sm">
                Contenu<span class="float-right text-xs text-slate-500">
                  {content.length} / 3 000
                </span><textarea
                  required
                  maxlength="3000"
                  bind:value={content}
                  class="field h-36"
                  placeholder="Que souhaitez-vous partager ?"></textarea>
              </label>
              <label class="block mt-4 text-sm">
                Date souhaitée <span class="hint">
                  · Heure de Paris, facultatif
                </span><input
                  type="datetime-local"
                  bind:value={date}
                  class="field"
                />
              </label>
              <label class="block mt-4 text-sm">
                Image <span class="hint">· Facultatif</span><span
                  class="relative block"
                >
                  <Link2
                    class="absolute top-3 left-3 text-slate-400"
                    size={18}
                  /><input
                    type="url"
                    bind:value={imageUrl}
                    class="field pl-10!"
                    placeholder="URL de l’image"
                  />
                </span>
              </label>
              <label class="drop">
                <ImagePlus />Choisir une image locale<input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  class="sr-only"
                  onchange={uploadImage}
                /><small>JPEG, PNG ou WebP · 1,5 Mo max.</small>
              </label>{#if imageId}<img
                  src={'/api/images/' + imageId}
                  alt="Visuel de la publication"
                  class="mt-3 max-h-48 rounded-xl object-contain"
                />
                <div class="mt-2 flex gap-3">
                  <button
                    type="button"
                    class="text-sm text-blue-600"
                    onclick={() => (imageId = null)}
                  >
                    Retirer
                  </button>{#if linkedin.connected && !linkedin.expired}<button
                      type="button"
                      class="text-sm text-blue-600"
                      onclick={sendImage}
                    >
                      Envoyer l’image à LinkedIn
                    </button>{/if}
                </div>{/if}<button class="button mt-5">
                <Save />Enregistrer
              </button>{#if editing}<button
                  type="button"
                  class="ml-4 text-sm"
                  onclick={clear}
                >
                  Annuler
                </button>{/if}
            </form>
          </section>
          <section class="card">
            <div class="flex flex-wrap gap-3 items-center justify-between mb-3">
              <h2><Files />Vos publications</h2>
              <select aria-label="Filtrer par statut" bind:value={filter}>
                <option value="">
                  Tous les statuts
                </option>{#each Object.entries(labels) as [key, title]}<option
                    value={key}
                  >
                    {title}
                  </option>{/each}
              </select>
            </div>
            <p class="mt-1 text-xs text-slate-500">
              Une approbation autorise la publication à échéance quand le mode
              réel est activé.
            </p>
            {#if selected.length}<div class="mt-3 flex flex-wrap gap-3">
                <button
                  class="text-sm text-blue-600"
                  onclick={() => transition('approve', selected)}
                >
                  Approuver la sélection ({selected.length})
                </button><button
                  class="text-sm text-slate-600"
                  onclick={() => transition('cancel', selected)}
                >
                  Annuler la sélection
                </button>
              </div>{/if}{#if filtered.length === 0}<div class="empty">
                <Inbox size={32} /><strong>
                  {filter ? 'Aucun résultat' : 'Aucune publication'}
                </strong>{#if filter}<button onclick={() => (filter = '')}>
                    Voir toutes les publications
                  </button>{:else}Vos brouillons apparaîtront ici.{/if}
              </div>{:else}<div class="mt-4 space-y-3">
                {#each filtered as post (post.id)}<article
                    id={'post-' + post.id}
                    class="rounded-xl border border-slate-200 p-4"
                  >
                    <div
                      class="flex justify-between gap-2 text-xs text-slate-500"
                    >
                      <span class={'badge ' + post.status}>
                        {labels[post.status] ?? post.status}
                      </span><span>
                        {post.publish_at
                          ? pretty(post.publish_at)
                          : 'Sans date'}
                      </span>
                    </div>
                    <p class="mt-3 text-sm whitespace-pre-wrap break-words">
                      {post.content}
                    </p>
                    <div class="mt-3 flex flex-wrap items-center gap-3">
                      {#if post.status === 'draft'}<label
                          class="text-xs text-slate-600"
                        >
                          <input
                            type="checkbox"
                            checked={selected.includes(post.id)}
                            onchange={(e) =>
                              selectPost(post.id, e.currentTarget.checked)}
                          /> Sélectionner
                        </label><button
                          class="text-sm text-blue-600"
                          onclick={() => edit(post)}
                        >
                          Modifier
                        </button><button
                          class="text-sm text-blue-600"
                          disabled={!post.publish_at}
                          onclick={() => transition('approve', [post.id])}
                        >
                          Approuver
                        </button>{/if}{#if post.status === 'draft' || post.status === 'approved'}<button
                          class="text-sm text-slate-600"
                          onclick={() => transition('cancel', [post.id])}
                        >
                          Annuler
                        </button>{/if}<button
                        class="text-sm text-slate-500"
                        onclick={() =>
                          historyPost === post.id
                            ? (historyPost = null)
                            : showHistory(post.id)}
                      >
                        Historique
                      </button>
                    </div>
                    {#if historyPost === post.id}<div
                        class="mt-3 border-t border-slate-100 pt-3 text-xs text-slate-600"
                      >
                        <strong>
                          Historique des tentatives
                        </strong>{#if attempts.length === 0}<p class="mt-2">
                            Aucune tentative.
                          </p>{:else}{#each attempts as attempt (attempt.id)}<p
                              class="mt-2"
                            >
                              {pretty(attempt.started_at)} · {attempt.mode ===
                              'simulation'
                                ? 'Simulation'
                                : 'Réel'} · {attempt.outcome}{#if attempt.error}<br
                                />{attempt.error}{/if}
                            </p>{/each}{/if}
                      </div>{/if}
                  </article>{/each}
              </div>{/if}
          </section>
        </div>
      {:else if view === 'calendar'}<div
          class="mt-5 flex flex-wrap justify-between items-center gap-4"
        >
          <div>
            <h1 class="text-3xl font-bold">Calendrier éditorial</h1>
            <p class="text-slate-500 mt-2">
              Dates souhaitées, affichées à l’heure de Paris.
            </p>
          </div>
          <div class="flex items-center gap-4">
            <button aria-label="Mois précédent" onclick={() => moveMonth(-1)}>
              <ChevronLeft />
            </button><strong class="capitalize">
              {new Intl.DateTimeFormat('fr-FR', {
                month: 'long',
                year: 'numeric',
              }).format(new Date(year, month, 1))}
            </strong><button
              aria-label="Mois suivant"
              onclick={() => moveMonth(1)}
            >
              <ChevronRight />
            </button>
          </div>
        </div>
        <section class="card mt-6 md:hidden">
          <h2><CalendarDays />Publications du mois</h2>
          {#each agenda as post (post.id)}
            <button
              class="block w-full text-left mt-4 border-t border-slate-100 pt-4"
              onclick={() => openPost(post)}
            >
              <span class="text-xs text-slate-500">
                {pretty(post.publish_at!)} · {labels[post.status]}
              </span>
              <span class="line-clamp-2 mt-1 break-all">{post.content}</span>
            </button>
          {:else}
            <p class="mt-4 text-slate-500">
              Aucune publication prévue ce mois-ci.
            </p>
          {/each}
        </section>
        <div class="card mt-6 overflow-x-auto hidden md:block">
          <div class="min-w-[700px] grid grid-cols-7 gap-1">
            {#each ['Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam', 'Dim'] as label}<div
                class="p-2 text-xs text-slate-500"
              >
                {label}
              </div>{/each}{#each days as day}<div
                class="min-h-28 rounded-lg border border-slate-100 bg-white p-2 text-sm"
              >
                {#if day}<span class="font-semibold">
                    {day}
                  </span>{#each postsForDay(day) as post (post.id)}<button
                      onclick={() => openPost(post)}
                      class="mt-2 block w-full text-left rounded bg-blue-50 p-2 text-xs text-blue-800 break-words"
                    >
                      {post.content.slice(0, 45)}
                    </button>{/each}{/if}
              </div>{/each}
          </div>
        </div>
      {:else if view === 'linkedin'}<h1 class="mt-5 text-3xl font-bold">
          Compte LinkedIn
        </h1>
        <section class="card mt-6">
          <h2>
            <span class="in">in</span>{linkedin.connected
              ? linkedin.name
              : 'Aucun compte connecté'}
          </h2>
          {#if linkedin.connected && linkedin.expires_at}<p
              class="mt-2 text-sm text-slate-500"
            >
              Expiration du jeton : {pretty(linkedin.expires_at)}
            </p>
            {#if linkedin.expiring}<p class="mt-3 text-sm text-amber-700">
                {linkedin.expired
                  ? 'Le jeton a expiré.'
                  : 'Le jeton expire bientôt.'} Reconnectez le compte.
              </p>{/if}{/if}{#if !linkedin.configured}<p
              class="mt-3 text-sm text-slate-500"
            >
              Configurez les identifiants LinkedIn et la clé de chiffrement dans
              le backend avant de vous connecter.
            </p>{/if}<button
            class="button mt-5"
            disabled={!linkedin.configured}
            onclick={connectLinkedin}
          >
            {linkedin.connected ? 'Reconnecter' : 'Connecter LinkedIn'}
          </button>{#if linkedin.connected}<button
              class="ml-4 text-sm"
              onclick={disconnectLinkedin}
            >
              Déconnecter
            </button>{/if}
          <p class="mt-4 text-xs text-slate-500">
            La connexion ne publie rien. Les jetons ne sont pas affichés.
          </p>
        </section>
      {:else}<h1 class="mt-5 text-3xl font-bold">Import / export</h1>
        <p class="mt-2 text-slate-500">
          Les publications importées restent des brouillons.
        </p>
        <section class="card mt-6">
          <h2 class="font-semibold"><Upload />Importer un fichier JSON</h2>
          <p class="mt-2 text-sm text-slate-500">
            Tableau de publications avec content, publish_at ISO 8601 avec
            fuseau, et image_url facultatif. Maximum 500 éléments et 1 Mo.
          </p>
          <input
            class="mt-5 block max-w-full text-sm"
            type="file"
            accept="application/json,.json"
            onchange={fileChange}
          />{#if preview}<h3 class="font-semibold mt-6">
              Aperçu · {preview.length} publication(s)
            </h3>
            <div class="max-h-96 overflow-auto mt-3 space-y-3">
              {#each preview as item}<article
                  class="rounded-xl border border-slate-200 p-4 text-sm"
                >
                  <div class="text-xs text-blue-600">
                    BROUILLON · {pretty(item.publish_at)}
                  </div>
                  <p class="mt-2 whitespace-pre-wrap break-words">
                    {item.content}
                  </p>
                  {#if item.image_url}<p
                      class="text-xs text-slate-500 mt-2 break-all"
                    >
                      Image : {item.image_url}
                    </p>{/if}
                </article>{/each}
            </div>
            <button class="button mt-5" onclick={confirmImport}>
              Confirmer l’import
            </button><button
              class="ml-4 text-sm"
              onclick={() => (preview = null)}
            >
              Annuler
            </button>{/if}
        </section>
        <section class="card mt-6">
          <h2 class="font-semibold"><Download />Exporter</h2>
          <p class="mt-2 text-sm text-slate-500">
            Les brouillons sans date sont exclus du fichier, car le format exige
            publish_at.
          </p>
          <button class="button mt-4" onclick={exportPosts}>
            Télécharger le JSON
          </button>
        </section>{/if}
    </main>
  </div>{/if}
