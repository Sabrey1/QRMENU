<script setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

const props = defineProps({
  price: { type: [Number, String], required: true },
  currency: { type: String, default: 'KHR' },
  currencySymbol: { type: String, default: '' },
})

const { locale } = useI18n({ useScope: 'global' })
const currencyCode = computed(() => String(props.currency || '').toUpperCase())
const symbol = computed(() => props.currencySymbol || ({ KHR: '\u17db', USD: '$' })[currencyCode.value])
const formattedPrice = computed(() => {
  const number = Number(props.price)
  if (!Number.isFinite(number)) return props.price
  return new Intl.NumberFormat(locale.value, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(number)
})
</script>

<template>
  <span>{{ symbol ? `${symbol} ${formattedPrice}` : `${currencyCode} ${formattedPrice}` }}</span>
</template>
