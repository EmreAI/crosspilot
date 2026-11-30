// Short talking points per suggestion: [condition, lead (why this client), line the broker can say].
// The first 3 that apply are shown, so order = priority. Never uses score, income or model drivers.
const POINTS = {
  Household: [
    [c => c.has_mortgage, "Mortgage", () => "The bank normally asks for home cover. We can add your belongings too."],
    [c => c.owns_home, "Own home", () => "Fire, water and storm damage can sit in one policy."],
    [c => !c.owns_home && !c.has_mortgage, "Rent or own?", () => "If you rent, you only need your belongings covered."],
    [c => c.children, "Children", () => "Damage your family causes to others can be included."],
    [c => holds(c, "Motor"), "Car with us", () => "Car and home in one place, one person to call."],
    [() => true, "Everyday risk", () => "A burst pipe can also cost you the neighbour's ceiling."],
    [c => c.age >= 60, "Comfort", () => "Many policies send a plumber or electrician when you need one."],
  ],
  Life: [
    [c => c.has_mortgage, "Mortgage", () => "It can pay off the loan, so your family keeps the home."],
    [c => c.children, "Children", () => "Your family could keep paying the bills without your income."],
    [c => c.self_employed, "Self-employed", () => "No employer cover behind you, so this closes the gap."],
    [(c, b) => b && b.max_age && b.max_age - c.age >= 0 && b.max_age - c.age <= 15, "Timing",
      (c, b) => `You are ${c.age}. ${b.product} accepts new clients up to ${b.max_age}.`],
    [c => c.age < 45, `Good moment`, c => `At ${c.age}, the premium is usually lower than later.`],
    [() => true, "Your choice", () => "You decide who receives the money."],
    [() => true, "Existing cover", () => "We first check what you already have, and only fill the gap."],
  ],
  Work: [
    [c => c.self_employed, "Self-employed", () => "This cover is compulsory when you work on your own account."],
    [c => !c.self_employed && c.age < 65, "Check first", () => "Any freelance work, or someone employed at home?"],
    [c => !c.self_employed && c.age >= 65, "Check first", () => "Do you still work, or employ someone at home?"],
    [c => c.self_employed && c.children, "Children", () => "Your family has support if you cannot work after an accident."],
    [c => c.self_employed, "Income", () => "It pays treatment and part of your income after a work accident."],
    [c => !c.self_employed, "If yes", () => "The cover is compulsory, and it pays treatment after an accident."],
    [c => !c.self_employed, "If no", () => "Your employer covers you. Nothing to buy."],
    [() => true, "Made to fit", () => "We set it to your real activity and income."],
  ],
  Health: [
    [(c, b) => c.age >= 55 && b && b.max_age == null, "Age", (c, b) => `At ${c.age} you can still join, with no upper age limit.`],
    [c => c.children, "Children", () => "You can look at cover for the whole family."],
    [c => c.self_employed, "Self-employed", () => "Faster appointments mean less time away from work."],
    [() => true, "Choice", () => "Private doctors and hospitals, next to the SNS."],
    [() => true, "Straight talk", () => "I show you waiting periods and exclusions before the price."],
    [c => c.age < 40, "Everyday use", () => "Useful already for dental, check-ups and quick appointments."],
  ],
  Motor: [
    [c => holds(c, "Household"), "Home with us", () => "Car and home in one place, one person to call."],
    [c => c.children, "Family car", () => "We check that everyone who drives is covered."],
    [c => c.age >= 60, "Comfort", () => "Roadside help and a replacement car can be included."],
    [() => true, "Renewal", () => "Tell me the date, and I compare before it renews."],
    [() => true, "Own damage", () => "We check whether third-party only is still right for your car."],
    [() => true, "Fair", () => "If your current policy is better, keep it."],
  ],
};
const holds = (c, lob) => c.products.some(p => p.lob === lob);

function pointsFor(c, r) {
  const b = r.products.best;
  return (POINTS[r.lob] || []).filter(([when]) => when(c, b)).slice(0, 3).map(([, lead, say]) => [lead, say(c, b)]);
}
