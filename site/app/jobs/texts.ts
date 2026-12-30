// The page texts of the jobs page, in the profile's viewer_language (lib/profiles.ts). Keys are the English
// text.
import type { ViewerLanguage } from "../../lib/profiles";

const TEXTS: Record<ViewerLanguage, Record<string, string>> = {
  en: {},
  es: {
    "Jobs of": "Empleos de",
    "Dark": "Oscuro", "Light": "Claro", "Sign out": "Cerrar sesión", "Profile": "Perfil",
    "Keyword": "Palabra clave", "title, description, company…": "título, descripción, empresa…",
    "Location": "Ubicación", "e.g. Barcelona": "p. ej. Barcelona",
    "Found from": "Encontrado desde", "Found to": "Encontrado hasta",
    "Stage": "Etapa", "All": "Todas",
    "Saved": "Guardado", "Applied": "Postulado", "Interview": "Entrevista", "Offer": "Oferta",
    "Rejected": "Rechazado",
    "Work mode": "Modalidad", "Remote": "Remoto", "Hybrid": "Híbrido", "On-site": "Presencial",
    "Hybrid (mentioned)": "Híbrido (mencionado)", "On-site (mentioned)": "Presencial (mencionado)",
    "Not stated (needs more info)": "Sin indicar (falta información)",
    "Not stated": "Sin indicar",
    "Not clear": "No está claro",
    "Not clear (says both remote and on-site)": "No está claro (dice remoto y presencial)",
    "Clear filters": "Borrar filtros", "of": "de", "jobs": "empleos",
    "Show jobs not seen for 14 days": "Mostrar los empleos no vistos en 14 días",
    "Show jobs found too far": "Mostrar los empleos demasiado lejos", "Too far": "Demasiado lejos",
    "No jobs match these filters.": "Ningún empleo coincide con estos filtros.",
    "Title": "Título", "Company": "Empresa", "Source": "Fuente", "Salary": "Salario", "Found": "Encontrado",
    "per hour": "por hora", "per day": "por día", "per week": "por semana", "per month": "por mes", "per year": "por año",
    "Published": "Publicado", "Last seen": "Visto por última vez", "Republished": "Republicado",
    "Published again: the latest publication date is shown":
      "Publicado de nuevo: se muestra la fecha de publicación más reciente",
    "show description": "ver descripción",
    "Start a run": "Iniciar una búsqueda", "Run going since": "Búsqueda en curso desde",
    "Run finished": "Búsqueda terminada", "Run failed": "Búsqueda fallida",
    "A run for this profile is already going": "Ya hay una búsqueda en curso para este perfil",
    "The run could not start": "No se pudo iniciar la búsqueda",
    "Jobs searched": "Empleos buscados", "Where": "Dónde", "Languages": "Idiomas",
    "Add job": "Añadir empleo", "New job": "Nuevo empleo", "Add place": "Añadir lugar", "New place": "Nuevo lugar",
    "Remove": "Quitar", "km around the places": "km alrededor de los lugares", "Save the search": "Guardar la búsqueda",
    "Search saved": "Búsqueda guardada", "The search could not be saved": "No se pudo guardar la búsqueda",
    "not found: write it as City, Country": "no encontrado: escríbelo como Ciudad, País",
    "Add at least one city": "Añade al menos una ciudad",
    "names several places, pick one:": "nombra varios lugares, elige uno:",
    "is not a known place. Did you mean:": "no es un lugar conocido. ¿Quisiste decir:",
    "is not in the town list (over 1,000 people).": "no está en la lista de ciudades (más de 1.000 habitantes).",
    "Add anyway": "Añadir de todos modos",
  },
};

/** `key` in `lang`; the English text when `lang` has none. */
export function translate(lang: ViewerLanguage, key: string): string {
  return TEXTS[lang][key] ?? key;
}
