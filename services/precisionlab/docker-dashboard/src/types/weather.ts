type WeatherValue = number | null;

// The weather endpoint serializes the SDK's typed arrays as objects keyed by index.
type WeatherSeries = Partial<Record<number, WeatherValue>> | null;

export interface Weather<Timestamp = string> {
	current: {
		time: Timestamp;
		temperature_2m: WeatherValue;
		apparent_temperature: WeatherValue;
		precipitation: WeatherValue;
		weather_code: WeatherValue;
		wind_speed_10m: WeatherValue;
	};
	hourly: {
		time: Timestamp[];
		temperature_2m: WeatherSeries;
		apparent_temperature: WeatherSeries;
		precipitation_probability: WeatherSeries;
		precipitation: WeatherSeries;
		rain: WeatherSeries;
		showers: WeatherSeries;
	};
	daily: {
		time: Timestamp[];
		temperature_2m_max: WeatherSeries;
		temperature_2m_min: WeatherSeries;
		apparent_temperature_max: WeatherSeries;
		apparent_temperature_min: WeatherSeries;
		sunrise: Timestamp[];
		sunset: Timestamp[];
		precipitation_sum: WeatherSeries;
		precipitation_hours: WeatherSeries;
		precipitation_probability_max: WeatherSeries;
		weather_code: WeatherSeries;
	};
}
