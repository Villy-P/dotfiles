<script lang="ts">
	import { resolve } from '$app/paths';
	import { getWeatherOutlook } from '#lib/weather.ts';
	import { CloudSun, Shirt, Umbrella } from '@lucide/svelte';
	import { Card } from '@valerius_petrini/corekit-ui';
	import { onMount } from 'svelte';
	import type { Weather } from '../types/weather';

	const headingId = $props.id();
	// The API has already shifted timestamps to Austin's local time.
	const weekday = new Intl.DateTimeFormat('en-US', { weekday: 'short', timeZone: 'UTC' });
	const conditions: Record<number, string> = {
		0: 'Clear',
		1: 'Mostly clear',
		2: 'Partly cloudy',
		3: 'Overcast',
		45: 'Fog',
		48: 'Freezing fog',
		51: 'Light drizzle',
		53: 'Drizzle',
		55: 'Heavy drizzle',
		56: 'Freezing drizzle',
		57: 'Freezing drizzle',
		61: 'Light rain',
		63: 'Rain',
		65: 'Heavy rain',
		66: 'Freezing rain',
		67: 'Freezing rain',
		71: 'Light snow',
		73: 'Snow',
		75: 'Heavy snow',
		77: 'Snow grains',
		80: 'Rain showers',
		81: 'Rain showers',
		82: 'Heavy showers',
		85: 'Snow showers',
		86: 'Heavy snow showers',
		95: 'Thunderstorms',
		96: 'Storms with hail',
		97: 'Heavy thunderstorms',
		99: 'Storms with hail'
	};

	let weather = $state<Weather>();
	let failed = $state(false);
	const advice = $derived(weather && getWeatherOutlook(weather));

	onMount(() => {
		const controller = new AbortController();
		void loadWeather(controller.signal);
		return () => controller.abort();
	});

	async function loadWeather(signal: AbortSignal) {
		try {
			const response = await fetch(resolve('/api/weather'), { signal });
			if (!response.ok) throw new Error(`Weather request failed (${response.status})`);
			weather = await response.json();
		} catch {
			if (!signal.aborted) failed = true;
		}
	}

	function condition(code: number | null | undefined) {
		return (code != null && conditions[code]) || 'Conditions unavailable';
	}

	function formatValue(value: number | null | undefined, unit: string, decimals = 0) {
		return value == null ? '—' : `${Number(value.toFixed(decimals))}${unit}`;
	}
</script>

<section aria-labelledby={headingId} class="w-full max-w-2xl">
	<Card class="gap-4">
		<header class="flex items-center gap-3">
			<CloudSun size={24} aria-hidden="true" />
			<div>
				<h2 id={headingId} class="font-semibold">Weather</h2>
				<p class="text-sm text-sub-text">Austin, TX</p>
			</div>
		</header>

		{#if weather && advice}
			<div class="flex flex-wrap items-end justify-between gap-x-8 gap-y-3">
				<div>
					<p class="text-3xl font-semibold tabular-nums">
						{formatValue(weather.current.temperature_2m, '°F')}
					</p>
					<p class="text-sm">{condition(weather.current.weather_code)}</p>
				</div>
				<dl class="grid grid-cols-3 gap-4 text-sm">
					<div>
						<dt class="text-sub-text">Feels like</dt>
						<dd>{formatValue(weather.current.apparent_temperature, '°F')}</dd>
					</div>
					<div>
						<dt class="text-sub-text">Wind</dt>
						<dd>{formatValue(weather.current.wind_speed_10m, ' mph')}</dd>
					</div>
					<div>
						<dt class="text-sub-text">Precipitation</dt>
						<dd>{formatValue(weather.current.precipitation, ' in', 2)}</dd>
					</div>
				</dl>
			</div>

			<div class="border-y border-sub-background-border py-3">
				<h3 class="mb-2 text-sm text-sub-text">Now and next 12 hours</h3>
				<ul class="flex flex-wrap gap-2 text-sm">
					<li
						class="flex items-center gap-2 rounded-md border border-sub-background-border px-2 py-1"
					>
						<Shirt size={16} aria-hidden="true" />
						{#if advice.jacket}
							<strong>Bring a jacket</strong>
						{:else}
							{advice.jacket === false ? 'No jacket needed' : 'Jacket guidance unavailable'}
						{/if}
					</li>
					<li
						class="flex items-center gap-2 rounded-md border border-sub-background-border px-2 py-1"
					>
						<Umbrella size={16} aria-hidden="true" />
						{#if advice.umbrella}
							<strong>Bring an umbrella</strong>
						{:else}
							{advice.umbrella === false ? 'No umbrella needed' : 'Umbrella guidance unavailable'}
						{/if}
					</li>
				</ul>
			</div>

			<div>
				<h3 id="{headingId}-forecast" class="mb-2 text-sm font-semibold">4-day forecast</h3>
				<!-- svelte-ignore a11y_no_noninteractive_tabindex (The overflow region needs keyboard focus for scrolling.) -->
				<div
					role="region"
					aria-labelledby="{headingId}-forecast"
					tabindex="0"
					class="snap-x snap-proximity overflow-x-auto rounded-md pb-2 focus-visible:outline-2 focus-visible:-outline-offset-2"
				>
					<ul class="flex gap-3">
						{#each weather.daily.time.slice(0, 4) as day, i (day)}
							<li
								class="w-44 shrink-0 snap-start rounded-md border border-sub-background-border p-3 text-sm"
							>
								<p class="font-semibold">{i === 0 ? 'Today' : weekday.format(new Date(day))}</p>
								<p class="text-sub-text">{condition(weather.daily.weather_code?.[i])}</p>
								<p class="mt-1 tabular-nums">
									{formatValue(weather.daily.temperature_2m_max?.[i], '°')} high ·
									{formatValue(weather.daily.temperature_2m_min?.[i], '°')} low
								</p>
								<p class="text-xs text-sub-text tabular-nums">
									{formatValue(weather.daily.precipitation_probability_max?.[i], '%')} precip. ·
									{formatValue(weather.daily.precipitation_sum?.[i], ' in', 2)}
								</p>
							</li>
						{/each}
					</ul>
				</div>
			</div>
		{:else}
			<p role="status" class="text-sm text-sub-text">
				{failed ? 'Weather is temporarily unavailable.' : 'Loading weather…'}
			</p>
		{/if}
	</Card>
</section>
