<script setup>
import MenuHeader from '../../../layout/header.vue'
import ComCurrency from '../../../components/ComCurrency.vue'
import MenuSlider from '../default_template/menu_slider.vue'
import { useMenu } from '../use_menu'

const props = defineProps({
  menu: { type: Object, default: null },
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' },
  needsShop: { type: Boolean, default: false },
  isLocal: { type: Boolean, default: false },
  variant: { type: String, default: 'default' },
})
const emit = defineEmits(['retry', 'choose-shop', 'open-shop'])
const { query, failedImages, searchOpen, searchInput, searchButton, shopSlug, toolbar, categoryNav, activeCategoryId, availableCategories, categories, showCategory, toggleSearch, clearSearch } = useMenu(props)
</script>

<template>
  <div class="page" :class="{ 'cosmetic-theme': variant === 'cosmetic', 'default-theme': variant !== 'cosmetic' }" id="top">
    <MenuHeader v-if="menu?.show_hide_appbar !== false" :variant="variant" :shop-name="menu?.name || ''" :logo-url="menu?.logo_url || ''" />

    <main class="container" :class="{ 'is-empty': menu && !loading && !error && !needsShop && !availableCategories.length }">
      <div v-if="loading" class="menu-skeleton" role="status" aria-live="polite">
        <span class="sr-only">{{ $t('loading') }}</span>
        <div class="skeleton skeleton-banner" aria-hidden="true"></div>
        <div class="skeleton-toolbar" aria-hidden="true">
          <div class="skeleton skeleton-search"></div>
          <div v-for="n in 3" :key="n" class="skeleton skeleton-category-tab"></div>
        </div>
        <div v-for="section in 2" :key="section" class="skeleton-section" aria-hidden="true">
          <div class="skeleton skeleton-heading"></div>
          <div class="skeleton-items">
            <div v-for="item in 2" :key="item" class="skeleton-card">
              <div class="skeleton-details"><div class="skeleton skeleton-name"></div><div class="skeleton skeleton-price"></div></div>
              <div class="skeleton skeleton-image"></div>
            </div>
          </div>
        </div>
      </div>

      <div v-else-if="needsShop" class="state">
        <h1>{{ $t('findShop') }}</h1>
        <p>{{ $t('shopHelp') }}</p>
        <form class="shop-form" @submit.prevent="emit('open-shop', shopSlug)">
          <label for="shop-slug">{{ $t('shopSlug') }}</label>
          <input id="shop-slug" v-model="shopSlug" :placeholder="$t('shopPlaceholder')" required />
          <button type="submit">{{ $t('showMenu') }}</button>
        </form>
      </div>

      <div v-else-if="error" class="state" role="alert">
        <h1>{{ $t('menuUnavailable') }}</h1>
        <p>{{ $t(error) }}</p>
        <div class="state-actions">
          <button type="button" @click="emit('retry')">{{ $t('tryAgain') }}</button>
          <button v-if="isLocal" class="secondary-button" type="button" @click="emit('choose-shop')">{{ $t('chooseAnother') }}</button>
        </div>
      </div>

      <template v-else-if="menu">
        <MenuSlider :slides="menu.banners || []" />
        <div v-if="availableCategories.length" ref="toolbar" class="menu-toolbar">
        <div class="search-slot">
        <div class="menu-controls" :class="{ 'is-open': searchOpen }">
          <button ref="searchButton" class="search-toggle" type="button" :aria-expanded="searchOpen" aria-controls="menu-search" :aria-label="$t(searchOpen ? 'closeSearch' : 'searchMenu')" @click="toggleSearch">
            <svg v-if="!searchOpen" viewBox="0 0 24 24" fill="none" aria-hidden="true"><circle cx="11" cy="11" r="7" stroke="currentColor" stroke-width="1.8"/><path d="m16 16 4 4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>
            <svg v-else viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>
          </button>
          <input v-show="searchOpen" id="menu-search" ref="searchInput" v-model="query" type="search" :aria-label="$t('searchMenu')" :placeholder="$t('searchPlaceholder')" @keydown.esc="toggleSearch" />
          <button v-if="searchOpen && query" class="clear-search" type="button" :aria-label="$t('clearSearch')" @click="clearSearch">
            <svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>
          </button>
        </div>
        </div>

        <nav v-if="availableCategories.length" ref="categoryNav" class="category-nav" :inert="searchOpen" :aria-label="$t('categories')">
          <a v-for="category in availableCategories" :key="category.id" :href="`#category-${category.id}`" :class="{ active: activeCategoryId === category.id }" :aria-current="activeCategoryId === category.id ? 'location' : undefined" @click.prevent="showCategory(category.id)">{{ category.name }}</a>
        </nav>
        </div>

        <div v-if="!availableCategories.length" class="empty-menu">
          <svg class="empty-menu-icon" viewBox="0 0 48 48" fill="none" aria-hidden="true"><rect x="10" y="7" width="28" height="34" rx="5"/><path d="M17 17h14M17 24h14M17 31h8"/></svg>
          <p class="empty">{{ $t('emptyMenu') }}</p>
        </div>
        <p v-else-if="!categories.length" class="empty">{{ $t('noResults', { query }) }}</p>

        <section v-for="category in categories" :id="`category-${category.id}`" :key="category.id" class="category">
          <div class="category-heading"><h2>{{ category.name }}</h2></div>
          <div v-if="category.items.length" class="item-list">
            <article v-for="item in category.items" :key="item.id" class="item">
              <div class="item-details">
                <h3>{{ item.name }}</h3>
                <strong class="price-chip"><ComCurrency :price="item.price" :currency="item.currency || menu.currency_code" :currency-symbol="item.currency_symbol" /></strong>
              </div>
              <img v-if="item.image_url && !failedImages.has(item.id)" class="item-image" :src="item.image_url" :alt="item.name" loading="lazy" @error="failedImages.add(item.id)" />
              <div v-else class="item-avatar" aria-hidden="true">{{ item.name.trim().charAt(0).toUpperCase() }}</div>
            </article>
          </div>
          <p v-else class="empty">{{ $t('emptyCategory') }}</p>
        </section>
      </template>
    </main>

  </div>
</template>

<style scoped>
.page { min-height: 100vh; display: flex; flex-direction: column; background: #fff; color: #1f2937; }
.container { width: 100%; max-width: 1080px; margin: 0 auto; padding: 40px 24px 80px; flex: 1; font-size: calc(1rem * var(--menu-font-scale, 1)); }
.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0; }
.skeleton { border-radius: 6px; background: #e9eeea; animation: skeleton-pulse 1.5s ease-in-out infinite; }
.skeleton-banner { width: 100%; height: clamp(180px, 30vw, 300px); margin-bottom: 24px; border-radius: 10px; }
.skeleton-toolbar { display: flex; gap: 12px; align-items: center; padding-bottom: 16px; border-bottom: 1px solid #e5e7eb; overflow: hidden; }
.skeleton-search { width: 44px; height: 44px; flex-shrink: 0; }
.skeleton-category-tab { width: 100px; height: 38px; flex-shrink: 0; }
.skeleton-section { margin-top: 40px; }
.skeleton-heading { width: 150px; height: 27px; margin: 0 auto 38px; }
.skeleton-items { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
.skeleton-card { min-height: 116px; display: flex; justify-content: space-between; gap: 16px; padding: 18px; border: 1px solid #e5e7eb; border-radius: 8px; }
.skeleton-details { flex: 1; }
.skeleton-name { width: 65%; max-width: 180px; height: 18px; }
.skeleton-price { width: 65px; height: 16px; margin-top: 16px; }
.skeleton-image { width: 92px; height: 92px; flex-shrink: 0; }
@keyframes skeleton-pulse { 50% { opacity: .5; } }
@media (prefers-reduced-motion: reduce) { .skeleton { animation: none; } }
h1, h2, h3, p { margin: 0; }
h1 { font-size: clamp(1.75em, 4vw, 2.25em); font-weight: 700; line-height: 1.2; overflow-wrap: anywhere; }
.menu-toolbar { position: sticky; top: 0; z-index: 4; display: flex; align-items: center; gap: 12px; min-width: 0; padding: 12px 0 16px; border-bottom: 1px solid #e5e7eb; background: #fff; }
.search-slot { width: 44px; height: 44px; flex-shrink: 0; }
.menu-controls { display: flex; align-items: center; gap: 10px; min-width: 0; }
.menu-controls.is-open { position: absolute; z-index: 1; top: 12px; left: 0; right: 0; background: #fff; border-radius: 8px; box-shadow: 0 3px 12px rgb(0 0 0 / 10%); }
.menu-controls input { flex: 1; min-width: 0; }
.menu-controls input::-webkit-search-cancel-button { -webkit-appearance: none; }
.clear-search { position: absolute; right: 6px; width: 36px; height: 36px; display: grid; place-items: center; padding: 8px; border: 0; background: #fff; color: #6b7280; }
.clear-search svg { width: 20px; height: 20px; }
.menu-controls.is-open input { padding-right: 44px; }
.search-toggle { flex-shrink: 0; width: 44px; height: 44px; padding: 10px; display: grid; place-items: center; color: #374151; background: #fff; border-color: #d1d5db; }
.search-toggle svg { width: 22px; height: 22px; }
.shop-form label { display: block; margin-bottom: 8px; color: #374151; font-size: .875em; font-weight: 600; }
input { width: 100%; padding: 12px 14px; color: #1f2937; background: #fff; border: 1px solid #d1d5db; border-radius: 8px; font-size: 1em; }
input::placeholder { color: #9ca3af; }
.category-nav { display: flex; flex: 1; min-width: 0; gap: 8px; overflow-x: auto; padding: 2px 0; scrollbar-width: none; }
.category-nav::-webkit-scrollbar { display: none; }
.category-nav a { flex-shrink: 0; padding: 9px 15px; border: 1px solid #e5e7eb; border-radius: 6px; color: #374151; text-decoration: none; font-size: .875em; font-weight: 600; }
.category-nav a:hover { border-color: #285a42; color: #285a42; }
.category-nav a.active { border-color: #285a42; color: #fff; background: #285a42; }
.category { margin-top: 20px; scroll-margin-top: 88px; }
.category-heading { margin-bottom: 8px; padding-bottom: 4px; text-align: center; }
.category-heading h2 { display: inline-block; }
.category-heading h2::after { content: ''; display: block; height: 4px; margin-top: 8px; border-radius: 999px; background: #285a42; }
h2 { font-size: 1.375em; font-weight: 700; }
.item-list { display: grid; grid-template-columns: repeat(var(--menu-columns, 2), minmax(0, 1fr)); gap: 12px; }
.item { position: relative; width: min(100%, var(--menu-card-width, 100%)); justify-self: center; min-width: 0; min-height: var(--menu-card-height, 116px); display: flex; flex-direction: row-reverse; align-items: center; justify-content: space-between; gap: 18px; padding: 12px; border: 1px solid #e5ebe6; border-radius: 14px; background: #fff; box-shadow: 0 2px 8px rgb(31 60 41 / 4%); transition: border-color .18s ease, box-shadow .18s ease, transform .18s ease; }
.item-details { min-width: 0; flex: 1; align-self: stretch; display: flex; flex-direction: column; align-items: flex-start; justify-content: center; padding: 6px 0; }
.item h3 { color: #26382c; font-size: 1.02em; font-weight: 650; line-height: 1.4; overflow-wrap: anywhere; }
.price-chip { display: inline-flex; align-items: center; max-width: 100%; margin-top: 9px; padding: 7px 11px; border: 1px solid #dce9df; border-radius: 8px; background: #edf5ef; color: #285a42; font-size: .9em; font-weight: 750; line-height: 1.2; white-space: nowrap; }
.item-image { width: min(60%, var(--menu-image-width, 92px)); height: var(--menu-image-height, 92px); flex-shrink: 0; object-fit: contain; border: 1px solid #edf1ed; border-radius: 10px; background: #f7f9f7; }
.item-avatar { width: min(60%, var(--menu-image-width, 92px)); height: var(--menu-image-height, 92px); flex-shrink: 0; display: grid; place-items: center; border: 1px solid #e3ece5; border-radius: 10px; background: #edf3ee; color: #285a42; font-size: 1.75em; font-weight: 600; }
@media (hover: hover) {
  .item:hover { transform: translateY(-2px); border-color: #cbd9ce; box-shadow: 0 8px 20px rgb(31 60 41 / 9%); }
}
.empty { color: #6b7280; margin-top: 24px; }
.container.is-empty { display: flex; flex-direction: column; }
.empty-menu { flex: 1; min-height: 240px; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; }
.empty-menu-icon { width: 56px; height: 56px; color: #a8b8ac; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.empty-menu .empty { margin-top: 16px; }
.state { max-width: 460px; margin: 40px auto; }
.state p { color: #6b7280; margin-top: 12px; line-height: 1.6; }
.shop-form { margin-top: 24px; }
button { padding: 11px 16px; border: 1px solid #285a42; border-radius: 6px; background: #285a42; color: #fff; font-weight: 600; cursor: pointer; }
.shop-form button { margin-top: 16px; }
.state-actions { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 24px; }
.secondary-button { background: #fff; color: #285a42; }
@media (max-width: 640px) { .container { padding: 32px 20px 60px; } .item-list { grid-template-columns: minmax(0, 1fr); } .skeleton-items { grid-template-columns: 1fr; } .item-image, .item-avatar { width: min(60%, var(--menu-image-width, 76px)); height: var(--menu-image-height, 76px); } .skeleton-image { width: 76px; height: 76px; } }
.cosmetic-theme .container { max-width: 1200px; }
.cosmetic-theme .item-list { grid-template-columns: repeat(var(--menu-columns, 3), minmax(0, 1fr)); gap: 16px; }
.cosmetic-theme .item { flex-direction: column-reverse; align-items: stretch; justify-content: flex-end; gap: 0; min-height: var(--menu-card-height, 0px); padding: 0; overflow: hidden; background: #fff; }
.cosmetic-theme .item-image, .cosmetic-theme .item-avatar { align-self: center; width: min(100%, var(--menu-image-width, 100%)); height: var(--menu-image-height, auto); aspect-ratio: 4 / 3; border-radius: 0; background: #f3f4f6; }
.cosmetic-theme .item-avatar { color: #6b7280; font-size: 2.5em; }
.cosmetic-theme .item-details { padding: 16px; }
.cosmetic-theme .item h3 { line-height: 1.4; }
.cosmetic-theme .item {
  border-color: #e5eae5;
  border-radius: 15px;
  box-shadow: 0 3px 12px rgb(27 52 36 / 5%);
  transition: transform .18s ease, border-color .18s ease, box-shadow .18s ease;
}
.cosmetic-theme .item-image, .cosmetic-theme .item-avatar { background: #f7f8f6; }
.cosmetic-theme .item-details { padding: 15px 16px 17px; }
.cosmetic-theme .item h3 { color: #1f3025; font-size: 1.02em; font-weight: 650; letter-spacing: -.015em; line-height: 1.35; }
.cosmetic-theme .price-chip { position: absolute; top: 10px; right: 10px; z-index: 1; margin-top: 0; border-color: rgb(255 255 255 / 75%); background: rgb(255 255 255 / 94%); color: #285a42; font-size: .92em; font-weight: 750; letter-spacing: .005em; box-shadow: 0 2px 8px rgb(27 52 36 / 10%); }
@media (hover: hover) {
  .cosmetic-theme .item:hover { transform: translateY(-3px); border-color: #cbd9ce; box-shadow: 0 10px 24px rgb(27 52 36 / 10%); }
}
@media (max-width: 640px) {
  .cosmetic-theme .item-list { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
  .cosmetic-theme .item-details { padding: 13px 13px 15px; }
}
@media (prefers-reduced-motion: reduce) { .cosmetic-theme .item { transition: none; } }
html[data-theme='dark'] .page { color: #e9eee9; background: #000; }
html[data-theme='dark'] .menu-toolbar { background: #000; border-color: #36463b; }
html[data-theme='dark'] .menu-controls.is-open { background: #1b2820; }
html[data-theme='dark'] .search-toggle, html[data-theme='dark'] .clear-search { color: #e9eee9; background: #243229; border-color: #526354; }
html[data-theme='dark'] input { color: #edf1ed; background: #19241d; border-color: #526354; }
html[data-theme='dark'] input::placeholder { color: #a7b8a9; }
html[data-theme='dark'] .category-nav a { color: #dbe8dd; background: #243229; border-color: #526354; }
html[data-theme='dark'] .category-nav a:hover { color: #fff; border-color: #91b59b; }
html[data-theme='dark'] .category-nav a.active { color: #fff; background: #376d4b; border-color: #78a688; }
html[data-theme='dark'] .category-heading h2::after { background: #8dbb96; }
html[data-theme='dark'] .item, html[data-theme='dark'] .cosmetic-theme .item { color: #eef3ee; background: #202b25; border-color: #3e5043; }
html[data-theme='dark'] .item h3 { color: #eaf1eb; }
html[data-theme='dark'] .cosmetic-theme .item h3 { color: #eef3ee; }
html[data-theme='dark'] .price-chip { color: #d8f0dc; background: #263a2c; border-color: #526d57; }
html[data-theme='dark'] .item-avatar, html[data-theme='dark'] .cosmetic-theme .item-avatar { color: #c0d4c3; background: #34473a; }
html[data-theme='dark'] .item-image, html[data-theme='dark'] .cosmetic-theme .item-image { background: #29372e; }
html[data-theme='dark'] .empty, html[data-theme='dark'] .state p { color: #becbc0; }
html[data-theme='dark'] .shop-form label { color: #e2e9e2; }
html[data-theme='dark'] .secondary-button { color: #d3ebd8; background: #24352a; border-color: #72967b; }
html[data-theme='dark'] .skeleton { background: #35463a; }
html[data-theme='dark'] .skeleton-toolbar, html[data-theme='dark'] .skeleton-card { border-color: #3e5043; }
.default-theme { color: #1d2b22; background: #f5f7f5; }
.default-theme :deep(.header) { border-color: #e6ebe7; background: rgb(255 255 255 / 96%); box-shadow: 0 1px 8px rgb(26 46 32 / 3%); }
.default-theme :deep(.header-inner) { padding-top: 17px; padding-bottom: 17px; }
.default-theme :deep(.brand) { color: #23372a; }
.default-theme :deep(.settings-button) { border-radius: 11px; }
.default-theme .container { max-width: 1120px; padding-top: 30px; padding-bottom: 72px; }
.default-theme .menu-toolbar { top: 0; gap: 12px; padding: 12px 0; border-bottom-color: #e3e9e4; background: rgb(245 247 245 / 94%); backdrop-filter: blur(14px); }
.default-theme .search-slot { width: 46px; height: 46px; }
.default-theme .search-toggle { width: 46px; height: 46px; border-radius: 12px; background: #fff; border-color: #dfe7e0; box-shadow: 0 2px 6px rgb(26 46 32 / 4%); }
.default-theme .menu-controls.is-open { top: 12px; border: 1px solid #e3e9e4; background: #fff; border-radius: 13px; box-shadow: 0 12px 28px rgb(26 46 32 / 12%); }
.default-theme .category-nav { gap: 9px; }
.default-theme .category-nav a { padding: 10px 16px; border-color: #e1e8e2; border-radius: 999px; background: #fff; color: #526257; transition: color .16s, background .16s, border-color .16s, box-shadow .16s; }
.default-theme .category-nav a:hover { border-color: #a9c4ae; color: #285a42; }
.default-theme .category-nav a.active { border-color: #285a42; color: #fff; background: #285a42; box-shadow: 0 3px 8px rgb(40 90 66 / 18%); }
.default-theme .category { margin-top: 30px; scroll-margin-top: 88px; }
.default-theme .category-heading { margin-bottom: 16px; padding: 0 2px 2px; text-align: left; }
.default-theme .category-heading h2 { color: #20372a; font-size: 1.4em; letter-spacing: -.025em; }
.default-theme .category-heading h2::after { width: 32px; height: 3px; margin-top: 9px; }
.default-theme .item-list { gap: 14px; }
.default-theme .item { border-color: #e3eae4; border-radius: 16px; box-shadow: 0 3px 12px rgb(26 46 32 / 4%); }
.default-theme .item h3 { color: #24372a; letter-spacing: -.01em; }
.default-theme .price-chip { border-color: #dce9df; border-radius: 9px; }
.default-theme .item-image, .default-theme .item-avatar { border-color: #edf1ed; border-radius: 11px; }
.default-theme .state { padding: 30px; border: 1px solid #e2e9e3; border-radius: 18px; background: #fff; box-shadow: 0 8px 24px rgb(26 46 32 / 5%); }
.default-theme .state h1 { color: #20372a; }
.default-theme button { border-radius: 10px; }
@media (hover: hover) {
  .default-theme .item:hover { border-color: #cbd9ce; box-shadow: 0 10px 24px rgb(26 46 32 / 9%); }
}
@media (max-width: 640px) {
  .default-theme .container { padding: 24px 16px 56px; }
  .default-theme .menu-toolbar { margin: 0 -2px; }
  .default-theme .category { margin-top: 24px; }
  .default-theme .item-list { gap: 11px; }
  .default-theme .item { gap: 14px; padding: 10px; border-radius: 13px; }
  .default-theme .item-image, .default-theme .item-avatar { border-radius: 9px; }
}
html[data-theme='dark'] .default-theme { color: #e9eee9; background: #121a15; }
html[data-theme='dark'] .default-theme :deep(.header) { background: #18221b; border-color: #2d3b30; }
html[data-theme='dark'] .default-theme :deep(.brand) { color: #edf3ee; }
html[data-theme='dark'] .default-theme .menu-toolbar { background: rgb(18 26 21 / 94%); border-color: #2d3b30; }
html[data-theme='dark'] .default-theme .search-toggle, html[data-theme='dark'] .default-theme .category-nav a { color: #dbe8dd; background: #1b2820; border-color: #344638; }
html[data-theme='dark'] .default-theme .category-nav a.active { color: #fff; background: #376d4b; border-color: #78a688; }
html[data-theme='dark'] .default-theme .category-heading h2, html[data-theme='dark'] .default-theme .item h3 { color: #edf3ee; }
html[data-theme='dark'] .default-theme .item { background: #1b251e; border-color: #304034; }
html[data-theme='dark'] .default-theme .item-image, html[data-theme='dark'] .default-theme .item-avatar { background: #243229; border-color: #35483a; }
html[data-theme='dark'] .default-theme .state { color: #e9eee9; background: #1b251e; border-color: #35483a; }
html[data-theme='dark'] .default-theme .state h1 { color: #edf3ee; }
@media (prefers-reduced-motion: reduce) { .default-theme .item, .default-theme .category-nav a { transition: none; } }
</style>
