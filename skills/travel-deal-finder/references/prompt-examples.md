# Travel deal finder: example prompts

Copy a prompt and change the cities, dates (including the year), and party to match your trip. You can ask in plain language or start with `$travel-deal-finder`. Prices and budgets in these examples are hypothetical, not offers.

**Quick start**

> $travel-deal-finder Find a hotel in Chicago for June 11-14, 2027, for two adults and a child who will be seven. We need to stay under $850 total. Which option would you choose and why?

You don't need to repeat the defaults: nonstop flights each way; two queen beds in a non-smoking room at a property that isn't adults-only; and a full-size sedan. Only the components you request are searched. Give children's ages **on the travel dates**. Say "must" for a deal-breaker and "prefer" for a tradeoff.

[Flights](#flights) | [Hotels](#hotels) | [Rental cars](#rental-cars) | [Combined trips](#combined-trips) | [Flexible trips](#flexible-trips) | [Follow-ups](#follow-ups)

## Flights

**Round trip, nearby airports, default nonstop.**
> Find round-trip flights from either ORD or MDW to Boston, May 7-10, 2027, for one adult and a nine-year-old. Try KAYAK first and check the airline's fare. Include one shared checked bag. If there are no qualifying nonstops, ask before looking at connections.

**One way, explicit connection limit.**
> Find a one-way economy flight from Portland, Oregon, to Savannah on April 14, 2027, for two adults. One connection is fine, but seven hours total including the layover is my limit. No self-transfers. Prefer arrival before 6 p.m. local time.

**Compare fare types for a family.**
> Compare basic and standard economy from Los Angeles to Honolulu, July 8-15, 2027, for two adults, a six-year-old and a one-year-old traveling in a separate seat. Which fare costs less after one checked bag and seat selection so an adult can sit beside each child?

## Hotels

**Multiple rooms, accessibility and mandatory fees.**
> Find two rooms near the San Diego Convention Center, June 6-9, 2027: one for two adults and a child aged eight, the other for two adults. One room must have a roll-in shower. Compare Hotels.com, Expedia and hotel-direct rates; include parking for one car and all mandatory fees. Flag anything the hotel won't confirm.

**Override the defaults.**
> Compare adults-only hotels in Palm Springs for two adults aged 35, May 9-12, 2027. We want one king bed, non-smoking, and free cancellation through May 5. Is a refundable direct rate better value than the cheapest prepaid rate? Show the prepaid rate separately; it doesn't meet our cancellation requirement.

**Opaque rates and vouchers.**
> Find a Boston hotel for two adults, May 20-23, 2027. I'm open to Priceline Express Deals and Travelzoo vouchers. Separate them from confirmed rooms if the bed type, property policy or redemption dates can't be verified. Is the discount worth the restrictions?

## Rental cars

**Local pickup, member pricing, same-branch return.**
> I need a car in downtown Sacramento from March 5 at 10 a.m. to March 19 at 10 a.m., 2027. Driver is 30; no airport pickup. Check Costco Travel first, then compare an online agency and the rental company directly. Include taxes and fees, mileage, fuel policy, cancellation and the cost of a second driver.

**One-way rental, different class.**
> Pick up a minivan at Denver airport July 6, 2027, at noon; return it at Colorado Springs airport July 12 at 4 p.m. The driver is 24. We need room for six people and three suitcases. Include the young-driver fee, one-way charge and one child seat. Don't substitute an SUV.

## Combined trips

**Flight + hotel; all-inclusive versus separate.**
> Price five nights in Cancun, August 8-13, 2027, from Dallas for two adults and children aged six and ten. Compare Costco Travel, Expedia and an all-inclusive specialist against booking separately. Match the flights, room, meal plan and airport transfers. Show any resort credit separately from cash due.

**Hotel + car; flights already booked.**
> Our flights to Portland, Oregon, are booked. Compare four hotel nights plus an airport rental car, bundled and separate, for two adults and a five-year-old; driver is 32. Pick up the car September 10, 2027, at 1 p.m. and return it September 14 at 10 a.m. Include hotel parking. Don't search flights.

**Flight + car; no hotel.**
> Two adults are staying with family in Minneapolis, July 2-6, 2027. Compare round-trip flights from Denver plus a car at MSP; driver is 28. Match the rental times to the flights. Is a flight-and-car deal cheaper than booking each directly? Leave lodging out.

**Flight + hotel + car; overnight arrival.**
> Two adults fly from New York to Dublin the evening of May 3, 2027, arriving May 4 and returning May 10. Compare a full package with separate bookings: six hotel nights, one room and an automatic car from arrival until our return flight; driver is 40. Price in USD, preserving the original EUR amounts. Verify that the package doesn't add a hotel night on May 3.

## Flexible trips

**Fixed destination, flexible dates.**
> Compare four-night trips from Seattle to San Diego for two adults in October 2027. We can leave on any Thursday or Friday. Shortlist three promising date pairs, verify flights and hotel for each, and show the cheapest of those three. Our hard cap is $1,600 for both of us combined.

**Flexible destination, fixed or flexible dates.**
> For two adults flying from Atlanta, compare a beach trip to San Juan, Miami or Cancun for March 12-16, 2027. We care more about total flight and hotel cost than the lowest airfare alone. Then tell us whether moving the entire trip by up to two days changes the winner.

**Regional alternative when explicitly allowed.**
> Two adults need to get from Osaka to Tokyo on April 12, 2027. Compare a nonstop flight with a train, including station or airport transfers and total travel time. Keep fares with unclear ticket collection or refund terms separate.

**No destination in mind yet.**
> Where can two adults fly nonstop from Detroit for a three-night getaway in May 2027? Suggest three destinations where flights and a hotel could fit under $1,200 total. Show exact dates and verified totals for the finalists, not calendar estimates.

## Follow-ups

Use these after a search; the skill can reuse the party, dates and other unchanged details.

- **Change one constraint:** "Keep everything else the same, but allow one connection each way. Neither direction may exceed nine hours including the layover."
- **Override a room preference:** "Keep two queens, but smoking rooms are acceptable this time. Confirm the room designation rather than assuming."
- **Refresh a quote:** "Rerun the same search now. Compare newly verified totals against my earlier quote; don't count the old price as still available."
- **Check a discount:** "I have access to an employee travel portal and Costco. Is either cheaper after fees? Use public or already-visible prices only; leave gated rates unranked and tell me what to check myself."
- **Choose value over price:** "Show the cheapest verified option and the best refundable option. How much extra am I actually paying for flexibility? Show future credits separately."
- **Handle missing evidence:** "If nothing meets my requirements, tell me which constraint ruled options out and which sites you couldn't verify. Don't relax the requirements without asking."
- **Hand off booking:** "Give me the verified booking link, total and cancellation deadline. If there's no verified offer link, label the search page and tell me what to check there. Don't reserve or purchase."

These prompts request one-time research. They do not start a price watch, sign in to accounts, enter personal or payment details, or make, change or cancel a reservation.
