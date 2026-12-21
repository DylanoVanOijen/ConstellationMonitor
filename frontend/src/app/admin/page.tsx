import Link from "next/link";

const sections = [
  {
    title: "Constellations",
    description: "Beheer constellatienaam, operator en categorie.",
    href: "/admin/constellations",
  },
  {
    title: "Architecture Versions",
    description: "Beheer architectuurversies en hun statussen.",
    href: "/admin/architecture-versions",
  },
  {
    title: "Orbital Shells",
    description: "Beheer orbital shells binnen concept-architectuurversies.",
    href: "/admin/orbital-shells",
  },
  {
    title: "Orbital Planes",
    description: "Beheer orbital planes binnen shells van concept-versies.",
    href: "/admin/orbital-planes",
  },
  {
    title: "Satellite Generations",
    description:
      "Beheer satellietgeneraties (ruimtevaartuigseries), onafhankelijk van architectuurversies.",
    href: "/admin/satellite-generations",
  },
];

export default function AdminDashboard() {
  return (
    <div className="max-w-7xl mx-auto">
      <div className="mb-8">
        <h2 className="text-2xl font-semibold text-white">Admin-dashboard</h2>
        <p className="mt-1 text-slate-400">
          Selecteer een beheersectie om te beginnen. De functionaliteit per
          sectie wordt in een volgende fase geïmplementeerd.
        </p>
      </div>

      <section className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
        {sections.map((section) => (
          <Link
            key={section.href}
            href={section.href}
            className="group block rounded-xl border border-slate-800 bg-slate-900/80 p-6 hover:border-cyan-700 hover:bg-slate-800/60 transition-colors"
          >
            <h3 className="text-lg font-semibold text-cyan-300 group-hover:text-cyan-200">
              {section.title}
            </h3>
            <p className="mt-2 text-sm text-slate-400">{section.description}</p>
            <span className="mt-4 inline-block text-xs font-medium uppercase tracking-wider text-cyan-400 group-hover:text-cyan-300">
              Openen
            </span>
          </Link>
        ))}
      </section>
    </div>
  );
}