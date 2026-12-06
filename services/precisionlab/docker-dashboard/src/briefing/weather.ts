import { getWeatherData } from '#lib/server/weather.ts';
import {
	getWeatherOutlook,
	hasPrecipitationRisk,
	HOUR_MS,
	JACKET_THRESHOLD
} from '#lib/weather.ts';
import { EmbedBuilder } from 'discord.js';
import { formatHour } from './util.ts';

type ForecastHours = ReturnType<typeof getWeatherOutlook>['hours'];

interface RainPeriod {
	start: number;
	end: number;
	hours: ForecastHours;
}

function getRainPeriods(hours: ForecastHours) {
	const periods: RainPeriod[] = [];

	for (const hour of hours) {
		if (!hasPrecipitationRisk(hour)) continue;

		// Open-Meteo reports precipitation for the hour ending at this timestamp.
		const start = hour.end - HOUR_MS;
		const last = periods.at(-1);
		if (last?.end === start) {
			last.end = hour.end;
			last.hours.push(hour);
		} else {
			periods.push({ start, end: hour.end, hours: [hour] });
		}
	}

	return periods;
}

function formatDailyTemperature(value: number | undefined, feelsLike: number | undefined) {
	const temperature =
		value != null && Number.isFinite(value) ? `${Math.round(value)}°F` : 'Unavailable';
	if (feelsLike == null || !Number.isFinite(feelsLike)) return temperature;
	return `${temperature} (AT ${Number(feelsLike.toFixed(1))}°F)`;
}

function formatRain(hours: ForecastHours) {
	if (!hours.length || hours.some(({ rain }) => rain == null)) return undefined;
	const inches = hours.reduce((total, { rain }) => total + (rain ?? 0), 0);
	if (inches <= 0) return undefined;
	return inches < 0.01 ? '<0.01 in' : `${inches.toFixed(2)} in`;
}

function formatRainPeriod({ start, end, hours }: RainPeriod) {
	const startLabel = formatHour(new Date(start).getUTCHours());
	const endHour = new Date(end).getUTCHours();
	const endLabel = endHour === 0 ? 'midnight' : formatHour(endHour);
	const peak = Math.round(Math.max(...hours.map(({ chance }) => chance ?? 0)));
	const rain = formatRain(hours);
	return [`${startLabel}–${endLabel}`, peak > 0 && `up to ${peak}% chance`, rain && `${rain} rain`]
		.filter(Boolean)
		.join(' · ');
}

export async function getWeatherEmbed() {
	const weather = await getWeatherData();
	// Weather timestamps are shifted to Austin wall-clock time before reaching the briefing.
	const through = new Date(weather.current.time).setUTCHours(24, 0, 0, 0);
	const { hours, umbrella } = getWeatherOutlook(weather, through);
	const feelsHigh = weather.daily.apparent_temperature_max?.[0];
	const feelsLow = weather.daily.apparent_temperature_min?.[0];
	const high = formatDailyTemperature(weather.daily.temperature_2m_max?.[0], feelsHigh);
	const low = formatDailyTemperature(weather.daily.temperature_2m_min?.[0], feelsLow);
	const lines = [`**High** ${high} – **Low** ${low}`];

	if (feelsLow != null && Number.isFinite(feelsLow) && feelsLow < JACKET_THRESHOLD) {
		lines.push('🧥 **Bring a jacket**');
	}

	if (umbrella) {
		lines.push('☂️ **Bring an umbrella**');
		const rain = formatRain(hours);
		if (rain) lines.push(`**Rain through midnight** ${rain}`);
		const rainPeriods = getRainPeriods(hours);
		if (rainPeriods.length) {
			lines.push(
				'',
				'**Precipitation windows (Austin time)**',
				...rainPeriods.map(formatRainPeriod)
			);
		}
	}

	return new EmbedBuilder()
		.setTitle('🌤 Austin Weather')
		.setDescription(lines.join('\n'))
		.setColor(umbrella ? 0xf5a623 : 0x5865f2);
}
