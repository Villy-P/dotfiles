import type { Weather } from '../types/weather.ts';

export const HOUR_MS = 60 * 60 * 1000;
export const JACKET_THRESHOLD = 60;
const PRECIPITATION_THRESHOLD = 30;

function available(value: number | null | undefined): number | undefined {
	return value != null && Number.isFinite(value) ? value : undefined;
}

export function getWeatherOutlook(
	{ current, hourly }: Weather<string | Date>,
	through = new Date(current.time).getTime() + 12 * HOUR_MS
) {
	const now = new Date(current.time).getTime();
	const temperature = available(current.apparent_temperature) ?? available(current.temperature_2m);
	const hours = hourly.time.flatMap((time, index) => {
		const end = new Date(time).getTime();
		if (end <= now || end > through) return [];

		const rain = available(hourly.rain?.[index]);
		const showers = available(hourly.showers?.[index]);
		return [
			{
				end,
				temperature:
					available(hourly.apparent_temperature?.[index]) ??
					available(hourly.temperature_2m?.[index]),
				chance: available(hourly.precipitation_probability?.[index]),
				precipitation: available(hourly.precipitation?.[index]),
				rain: rain == null || showers == null ? undefined : rain + showers
			}
		];
	});

	const temperatures = [temperature, ...hours.map((hour) => hour.temperature)].filter(
		(value) => value != null
	);
	const coolest = temperatures.length ? Math.min(...temperatures) : undefined;
	const umbrella = (available(current.precipitation) ?? 0) > 0 || hours.some(hasPrecipitationRisk);

	return {
		hours,
		jacket: coolest == null ? undefined : coolest <= JACKET_THRESHOLD,
		umbrella:
			umbrella || hours.some(({ chance, precipitation }) => chance != null || precipitation != null)
				? umbrella
				: undefined
	};
}

export function hasPrecipitationRisk(hour: { chance?: number; precipitation?: number }) {
	return (hour.chance ?? 0) >= PRECIPITATION_THRESHOLD || (hour.precipitation ?? 0) > 0;
}
