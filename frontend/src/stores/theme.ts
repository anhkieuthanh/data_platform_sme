import { writable } from 'svelte/store';

const initialTheme = typeof window !== 'undefined' ? (localStorage.getItem('dataflow_theme') || 'dark') : 'dark';
export const theme = writable<string>(initialTheme);

theme.subscribe(value => {
  if (typeof window !== 'undefined') {
    localStorage.setItem('dataflow_theme', value);
  }
});
