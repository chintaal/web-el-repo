The Goal: A Process of Ongoing Improvement
==========================================

1-Page Summary
--------------

 Productivity is defined as bringing you closer to your goal. Every action that brings you closer to your goal is productive. Every action that does not bring you closer is not productive, even if it seems so.


The Goal of every business is to make money. Likewise, activities that do not bring you closer to making money are not productive.


* Beware of defining subgoals that do not really drive toward the Goal, like production efficiency, team size, money raised, etc.


Organizations can be measured by 3 metrics: Throughput, Inventory, and Operational Expense.


* Throughput: the rate at which the system generates money through sales
* Inventory: all the money system has invested in purchasing things it intends to sell
* Operational expense: all the money the system spends to turn inventory into throughput


Ideally, your activities improve all three at once.


* Many companies focus primarily on decreasing operating expense, which can lead to unproductive behaviors that stifle throughput. Instead, switch your mindset to increasing throughput.


**The bottleneck of the system determines the throughput of the entire system.**


* By definition, the throughput of the system cannot be greater than the capacity of the bottleneck. Where is the weakest link in the chain?
* This means **the value of an hour lost at the bottleneck is equal to the value of the entire system**.
	+ Even if a bottleneck costs $5/hour to run, if the factory is producing $1000 of goods per hour, then an hour of the bottleneck idling is costing $1000/hour.
* Constraints can be equipment, people, or policies.


Increase capacity at the bottleneck through a variety of interventions.


* Prevent idling by **running the bottleneck all the time, ensuring inventory upstream of the bottleneck, and preventing back-ups at the bottleneck**.
* Bypass parts past the bottleneck if it’s not strictly necessary.
* Improve quality of upstream work to prevent bottleneck working on poor-quality work.
* Add new producers (eg machines, people) at the bottleneck, even if they’re less efficient.
* Outsource bottleneck capacity to outside the organization.
* (If you’re a bottleneck as a human manager or a worker, and not a factory step, consider implementing analogues of each of the above)


The non-bottlenecks should be synchronized with the bottleneck, which means idling at non-bottlenecks is acceptable. If both the bottleneck and non-bottleneck go full steam ahead, the non-bottleneck will produce surplus inventory, which adds cost and causes traffic jams.


To coordinate this, use Drum-Buffer-Rope


* Drum: pace non-bottlenecks production rates with bottleneck rates
* Buffer: provide enough buffer inventory upstream of bottleneck to prevent idling
* Rope: allow up to a threshold max surplus inventory, after which the non-bottleneck is idled


Coachpilot Introduction
----------------------

 *The Goal* is a classic management text, and on Jeff Bezos’s short-list of books recommended to new managers.


The Goal is written in the form of an allegory, where a manufacturing plant manager has to reduce a large backlog of orders and improve factory throughput. Its management lessons are interwoven with the manager’s epiphanies. Because we felt the lessons were more important than the narrative, we’ve focused on the teachings and theory, and we’ve summarized the narrative in a chapter at the end.


What can you apply the lessons in this book to? It’s an easy leap to apply *The Goal* to manufacturing, operations, supply chain, and automation problems.


It takes a bit more thinking to apply it to knowledge work, larger projects, or your personal life, but the principles are generalizable. To really get the most out of this *The Goal* book summary, think constantly about how you can apply it to your own situation - whether that’s closing sales clients, creating software products, managing a team, or writing books.


Take the advice of Ray Dalio in *Principles*: view yourself top-down as a machine, digesting inputs and creating outputs. From this perspective, you’ll be capable of studying and optimizing yourself.


Part 1: The Goal and Metrics
----------------------------

 **Productivity is bringing a company closer to its goal.** 


* Every action that brings a company closer to its goal is productive.
* Every action that does not bring a company closer to its goal is not productive.


**Defining the Goal is critical. The Goal of every business is to make money. Without money, the company is dead.**


* Do not deceive yourself into picking a subgoal - like decreasing cost per part, employing good people, manufacturing efficiency, product creation, quality, satisfaction, cutting-edge technology, market share. **None of this matters unless it meets the Goal.**
* Be wary of separate departments overoptimizing their subgoals without meeting the main goals. Like purchasing being more cost-effective and renting warehouses to store excess inventory, which can make the whole company less profitable.


**If you improve efficiency at one step without increasing overall output, you are *not* being more productive.** You might even be causing an excess inventory and increasing cost per good sold.


* For example, imagine if you added a robot at one part of the assembly line. To justify the cost, you drive it at max capacity, which requires feeding it a lot of upstream supply, and also causes downstream accumulation. The cost-per-part at that step is low, but the system overall suffers, and cost per output actually increases.


**What is the minimum number of measurements you need to know if you’re making money?**


* Net profit (the more positive the better)
* ROI (relative, to tell what the base is)
* Cashflow (to make sure the company stays alive)


**How do you convert these highest-level metrics to ones that are more actionable day-to-day?**


* **Throughput**: the rate at which the system generates money through *sales*
* **Inventory**: the money the system has invested in purchasing things to sell
	+ In other words, this is money that is currently stuck in the system
	+ Any investment that you can sell is inventory.
		- R&D that can be sold, like a patent, is inventory. In contrast, R&D to improve throughput can’t be sold and isn’t inventory.
* **Operational Expense**: the money the system spends in order to turn inventory into throughput
	+ Includes labor, leases, R&D to improve throughput
	+ It’s better not to consider where value is added - don’t get caught up over whether a dollar is investment or expense. If it’s not part of the packaged product being sold, it’s an operational expense.
* Ideally, you should try to improve all three at once.
	+ For example, if you install robots, it should increase throughput by increasing sales, decrease inventory needed, and/or reduce labor costs.
* Be wary of a change that affects only one of these metrics - there may be second-order effects that backfire.
	+ For example, reducing labor to reduce operational expense may decrease throughput.


**If you make a subpart more efficient, you do not raise your competitive advantage if it does not increase output or reduce cost.**


* Adding robots to improve step efficiency, without reducing workers or increasing output/sales, does not increase profits.
* “Economies of scale” can be deceptive when you focus on a narrow substep, like cost per part. The real metrics to care about are total products produced and cost per product; increasing efficiency at one step may aggravate the other steps.
* Fallacy: “we have to run our robots constantly, otherwise we’d lose our savings on cost per part and efficiencies go down.” This increases inventories and operational expense, because the parts pile up at the bottleneck.


Says the mentor in *The Goal*: “A plant in which everyone is working all the time is very inefficient.” There *must* be a bottleneck along the chain; idling the rest of the chain prevents inventory from piling up.


Exercise: Define Your Goal
--------------------------

 Make sure you’re focusing on the right output and not just wasting time.


Part 2: The Fallacy of Average Production Rates
-----------------------------------------------

 In manufacturing, a balanced plant tries to match average capacity of every resource exactly with market demand. Any resource beyond the average rate is seen as extraneous, so it is either put to use or eliminated. This is the traditional mode of thinking at the protagonist’s company in *The Goal*.


However, two interconnected concepts make the balanced plant backfire, thus decreasing throughput, increasing inventory, and increasing carrying costs:


* **Dependent events -** one part of the chain depends on the upstream part.
	+ The speed of the downstream part is constrained by the upstream part - if the upstream part isn’t delivering, the downstream part can’t do any work.
* **Statistical fluctuations -** many factors cannot be predicted precisely
	+ Even at an average steady state rate, there are fluctuations in production. Someone may produce 2 widgets per minute on average, but at times he produces 2.5 and at times he produces 1.
	+ Larger events - machines may break down; workers many get sick; inclement weather may arrive.


Fluctuations happen regularly at each part in the chain. However, **each downstream part can only catch up to the extent that the upstream part permits it to.** Negative fluctuations bring down every later step of the chain; positive fluctuations are constrained by the next bottleneck. Over time, this causes a lower than expected average throughput.


* Let’s say there are three tools in a series - X → Y → Z. They can each work at an average of 5 units/hour, with fluctuations around this average. Each hour, parts from one tool are moved to the next one.
* If X suddenly produces 3 units in 1 hour, then in the next hour, Y can only produce 3 units from X, *even if* Y could actually work at 6 units/hour in that hour.
* For the system to make up time for every negative fluctuation, both X and Y need to work at above-average rates in synchrony.
	+ In a complex chain with many parts, this is difficult.
* In contrast, if X gets a boost. suddenly produces 10 units in 1 hour, Y can still only produce 5 units per hour, so the gain in X is stifled by the inability of Y to meet X’s boost.


As explained in the next sections, the solution is not to balance average capacity with demand, but rather **to balance *flow* or *throughput* with demand**. The way to do this is a drum-buffer-rope system, where the bottleneck determines the throughput and inventory of the entire system.


We’ll explain all of this with an analogy.


### Analogy of the Hiking Line


Imagine a troop of 10 boys hiking single-file on a narrow trail in the woods. The leader of the pack sets a comfortable pace that everyone on average should be able to meet.


Every boy is only able to catch up to the boy in front - he can’t pass the boy in front. Thus, the speed of each boy is constrained by the boy in front.


Analogy to manufacturing: the first boy is the most upstream step; the last boy measures throughput; the distance in between is inventory.


Here’s an example of a **negative fluctuation**


* Say the 3rd boy in line stops to tie his shoes, increasing the gap between him and the 2nd boy. The 4th boy runs into the 3rd boy and has to match his slower pace. Even if he could walk faster, the 4th boy is constrained.
* The 3rd boy gets back up and hurries to make up the distance to the 2nd boy. But the 4th boy is already tired and can’t jog, thus increasing the lag.
* These fluctuations happen at different points throughout the chain. The 6th boy gets tired and holds up the 7th boy, who is energetic but can’t get past the 6th. Then as the 6th boy regains steam, the 7th boy gets tire and lags behind.
* Inevitably, even though all the boys are at the *same average rate*, the gap between first and last boy increases. **The fluctuations are accumulating because the ability to go faster than average is restricted by your upstream step.**
* This gap can be closed only if the last boy - and all the boys in front of him - all move much faster than the first boy.


Let’s say to relieve these pesky dependencies, you order all the boys in speed, with **fastest leading the pack**. All boys can now move unconstrained and operate at their individual peak efficiencies. However, the distance between the first boy and the last boy will incrementally grow, unbounded.


* This is what happens when you concentrate on single-step efficiency without focusing on throughput. All steps are working at full steam, but inventory progressively increases. The fastest step is churning out work ceaselessly, but the other steps can’t catch up.


To solve this accumulating gap, let’s try a new solution: **order the boys with slowest first and holding up the line for all other boys**. On the surface, this seems very inefficient - the other boys are nowhere near their peak efficiency, and they’re all running into the next boy.


However, there are a few key advantages:


* The bottleneck is now quite obvious. We can now increase throughput by speeding up the slowest boy in front. For instance, we can redistribute the slowest boy’s backpack load to the other boys.
* Inventory - the distance between the first and last boy - is now dramatically reduced. All boys are producing just enough to match the pace of the first slow boy.


This wonderful analogy should make clear the flaws of defining the average of all steps, without regard to the overall throughput and the bottleneck steps. In the next chapters, we’ll discuss how to identify the bottleneck and improve it.


Part 3: The Importance of the Bottleneck
----------------------------------------

 The critical concept in the book is **identifying the bottleneck, or the key constraint that holds back throughput**. While this sounds like common sense, it can be hard to objectively identify your own bottlenecks when you’re in the thick of work.


### Building Blocks of Manufacturing Flows


Relationships between a bottleneck (X) and non-bottleneck (Y) can be summarized in the following 4 diagrams:


Y → X


* The non-bottleneck feeds to the bottleneck
* Y has excess capacity. Letting both X and Y run continuously will build up inventory in front of bottleneck X.


X → Y


* The bottleneck feeds the non-bottleneck.
* Y is starved for inventory to process and marches to the beat of X’s drum. This is totally fine, even if Y is idling at times. No inventory builds up in front of Y.


X → Assembly ← Y


* Parts passing through X and Y flow into a joint step of assembly.
* Working Y out of pace with X produces inventory in front of assembly.


X → Product A | Y → Product B


* Here X and Y are independently operating for separate marketing demands.
* If X cannot produce enough to meet market demand, then the constraint for product A is bottleneck X.
* If Y can produce more than enough to meet market demand, then the constraint for product B is not Y - it is market demand. Y can produce more than the market demands for the sake of “efficiency,” but this will lead to excess product B inventory, increasing costs.


In all these blocks, **Y never determines throughput for the system**. Throughput instead is determined by bottleneck X, or market demand.


### The Massive Cost of the Bottleneck


Any time that the bottleneck isn’t working is lost time forever that cannot be made up at any other part in the system.


**An hour lost at the bottleneck causes a loss in total throughput equal to the hourly capacity of that bottleneck.** This is an important concept.


* If the total throughput is a thousand dollars per hour, then the bottleneck is processing at a thousand dollars per hour, *even if the literal operational costs or the parts going through it cost much less*.
* Alternatively, take the *entire* operating expense of the factory, divided by the hours worked by the bottleneck - that’s the **actual cost of the bottleneck**.


In other words, a loss in the bottleneck means a loss to the entire operation, and should be viewed with such gravity


Other losses in *effective* throughput are also similarly costly. For example, feeding low-quality parts through the bottleneck will cause rejection later, leading to effectively lower throughput.


While time lost from the bottleneck can be made up for by hurrying non-bottlenecks, any extra effort here typically adds to operational expense (eg overtime pay). Ideally, the bottleneck is simply maintained at peak capacity at all times.


### Identify the Bottleneck


The bottleneck is any resource whose capacity is equal to or less than the demand placed on it. Here are a few ways to find it.


**Identify the bottleneck by seeing where you have the greatest upstream inventory piling up**, and low inventory at the next step. If the non-bottlenecks are producing at equal rates (eg 100 parts/hour), the slowest step will have the largest upstream inventory.


Alternatively, see which downstream steps are most in demand of upstream parts and are idling. If you decrease inventory sizes, you will see which work center, if stopped, halts the whole line.


* Analogy of rocks and water: the water level corresponds to inventory, while rocks are problems disturbing the flow. Lower the water level until a rock sticks out. Solve that problem, then lower the water level further.


Alternatively, in a more brute-force comprehensive way, define your market demand (by sales), then compare the productivity of each step of the chain to this demand.


Exercise: Identify Your Bottleneck
----------------------------------

 Find the bottleneck that’s decreasing your total throughput.


Part 4: Identifying and Improving the Bottleneck
------------------------------------------------

 Now that we know the bottleneck is hugely significant, we’ll learn how to improve the bottleneck’s capacity.


### Five Focusing Steps for Improvement


In *The Goal*, Goldratt describes the 5-step process for continuous improvement:


1. IDENTIFY the system’s constraint.
2. OPTIMIZE the system’s constraint. Squeeze more capacity out of the constraint.
3. SUBORDINATE all the non-constraints to the above decisions.
4. ELEVATE the system’s constraint. Add more capacity to the constraint.
5. If in the previous steps the constraint no longer remains the constraint, go back to step 1 for the new constraint.


We’ve discussed identification in the previous chapter. We’ll now dive more deeply into improvement.


### Increase Capacity at the Bottleneck


The protagonist of *The Goal* book undergoes multiple iterations of increasing capacity as his bottleneck to increase overall throughput. Without detailing every struggle, in this book summary we’ll cover common causes of reduced capacity at bottlenecks, and fixes to increase capacity.


(Coachpilot note: This is a good point to consider your own work or life in this context, and to construct effective ways to relieve your personal bottlenecks.)


#### Common Contributors to Bottlenecks


* The machine is running inefficiently, performing unnecessary steps or with high setup/switching costs.
* The machine is running efficiently, but there simply aren’t enough machines
* The machine isn’t being run for the maximal number of hours
* The step requires a long batch period, and batches are not fully filled.
	+ Eg running a dishwasher - each cycle takes 2 hours and more dishes can’t be added midway through
* Poor quality upstream parts waste bottleneck time, because the bottleneck processes them into a product that is later rejected.
* Working on parts you don’t need urgently diverts capacity from the more important backlog.
* Occasionally, the bottleneck doesn’t have the upstream inventory to work at full capacity (and technically isn’t the bottleneck at that moment).
	+ This may be because the non-bottlenecks are working on non-bottleneck parts or haven’t built up inventory.
* Machines run idle because people are redistributed to work on non-bottlenecks.


#### Fixes to Bottlenecks


We can divide this into a few themes.


**Improve the Bottleneck Itself**


* Skip unnecessary steps or decreasing setup/switching costs.
* Add on supplements to increase bottleneck capacity, even if they’re less efficient
* Guarantee round-the-clock production at the bottleneck.
	+ Example: Eliminate lunch breaks and downtime.
* Permanently staff people at bottlenecks to decrease idle time.
	+ Eg have people waiting by dishwasher to prepare loads and unload immediately.
	+ Remember that the cost of a lost hour at this bottleneck is very expensive, and possibly well worth people idling on standby.


**Improve What the Bottleneck is Working On**


* Focus the bottleneck only on parts that are needed today, not for safety’s sake tomorrow.
	+ Order the work in terms of first in, first out - clear the backlog first to guarantee important work is being done.
* Allow parts to skip the bottleneck step if it’s not *necessary*.
* Collect accurate statistics on bottleneck operations to make better decisions.


**Optimize the System for the Bottleneck**


* Redistribute capacity from non-bottlenecks to the bottleneck (e.g. more workers).
* Make sure there is extra inventory ahead of the bottleneck so it can always be running at full capacity.
* Take some of the load on the bottleneck and redistribute to non-bottlenecks, if the same function can be performed.
* Do quality control upstream of the bottleneck to prevent time processing substandard parts.
* Tag parts that will go to the bottleneck as higher priority, so they get processed first and you guarantee inventory in front of the bottleneck. The bottleneck gets an express lane.
* Announce the importance of bottleneck to the entire team, so they understand the priority of processing for the bottleneck.
* Check upstream steps to see if adjustments can be made that decrease load on bottleneck.
	+ In *The Goal*, the team discovers that running an upstream milling step more efficiently leads to requiring heat treatment. If this is slowed down, then the parts can skip heat treatment. In this case, **lowering efficiency at one step actually increases throughput**.
* Outsource the bottleneck outside the organization.


(Coachpilot suggestion: take some time to consider how to apply these to your own life. For example, say you’re a manager who wants to improve your throughput. Consider the **above fixes directly applied to a manager**, whose time can often be the bottleneck of an organization’s throughput:


* Increase your time on tasks that you are uniquely good at (ideally, these are higher leverage tasks). Train others to take over your lower level responsibilities.
* Allow workers to bypass you for permission for smaller decisions. Don’t require everything to pass by your desk.
* Prevent idle time by enforcing meetings starting on time with everyone present.
* Track your backlog so that more important items are worked on first, then process in first-in first-out order.)


### Market Demand and Throughput


Ideally, **the flow through the bottleneck should match market demand**. Producing more than this will increase inventory of finished product. Too much inventory will hinder flexibility through sunk cost fallacy - you’ll be reluctant to adapt to new market demands, because it would mean writing down your old inventory.


Instead, **when you have surplus capacity, try to increase sales to make use of this capacity.** Because you’re already paying for the fixed costs, you can lower prices to above material (marginal) cost to simulate more demand. This will decrease your overall cost per product.


### Finding the New Constraint


If you do your work right, you’ll find that the constraint is no longer holding up the system, and the constraint has moved somewhere else. Here are a few tips on how to deal with this.


**Different constraints can require very different optimizations.** Don’t assume that what you applied to the first constraint can solve any other constraint.


Don’t overcorrect for the constraint you just fixed. Overcorrection can be counterproductive. If you obsess about preventing the bottleneck from idling and exceed market demand, you’ll produce surplus inventory.


### Coachpilot Exclusive: Applications to Non-Manufacturing Work


While The Goal is literally concerned with manufacturing, its principles are generalizable to any work system in which multiple parts contribute to a single goal.


**Consider asking yourself these questions:**


* Are you refusing profitable work because you don’t have enough throughput? If so, find your bottleneck and alleviate it.
* How can you cut batch size to increase efficiency?
* Where is the weakest link in your chain?
* Are you currently the bottleneck for any throughput? How can you tell?
* What are 3 ways you can relieve yourself as the bottleneck?


Exercise: Improve Your Bottleneck
---------------------------------

 Try to increase capacity at your bottleneck. This might not be a machine in an assembly line, but also your knowledge work or personal life.


Part 5: Structuring Around the Bottleneck
-----------------------------------------

 Once you identify the bottleneck and improve its capacity, you may find other problems arising that decrease throughput. In the narrative, the team goes through multiple iterations of solving problems, yielding the below principles.


### Keep Non-bottlenecks Synchronized with the Bottleneck


In the story, the team identifies a robot as the bottleneck. They devise a system whereby all parts destined for the bottleneck are always worked on at highest priority at non-bottleneck steps. This increases throughput temporarily, until they discover that at final assembly, suddenly there are shortages in non-bottleneck parts while there is massive inventory upstream of the bottleneck. How could this be?


They discover that they were **running non-bottlenecks at full-speed** and cranking out bottleneck parts **far in excess of what the bottleneck could process**. In turn, the non-bottlenecks had insufficient capacity to produce their non-bottleneck parts.


To avoid this, **you must synchronize the non-bottlenecks with the bottleneck**, to prevent massive deviations. Goldratt proposed the **Drum-Buffer-Rope** method, as follows:


#### Drum


**The bottleneck dictates the pace of production of non-bottlenecks.**


Analogy: the slow boy scout beats a drum, and others take steps with the drum beat. **If the boy scout beats more slowly, everyone else steps more slowly.**


Similarly, a machine may regularly report its production rate, and the non-bottlenecks adjust their own rates up and down accordingly.


Release starting materials to the non-bottlenecks strictly at the drumbeat rate.


* The lead time can be calculated so the starting resources pass through upstream steps and arrive just in time at the bottleneck.
* Similarly, all independent non-bottleneck routes can be timed so that all parts meet at assembly simultaneously.


#### Buffer


**The bottleneck should have surplus inventory upstream so it doesn’t idle.**


Analogy: non-bottleneck boys can scout ahead, clear brush so the bottleneck boy can keep walking at normal pace without having to stop.


This buffer allows for “good enough” scheduling rather than needing to be perfectly accurate.


Goldratt suggests choosing a time buffer equal to half the current lead time, then decreasing or increasing as deadlines or hit or missed.


#### Rope


**When non-bottlenecks exceed a certain surplus level, they idle.**


Analogy: tie a rope between the boy in the front and the bottleneck boy, and limit the maximum distance between the two.


Similarly, prevent work-in-process inventory from exceeding a threshold level.


* Henry Ford purposely limited space for inventory to detect bottlenecks.
* In Toyota manufacturing, inventory is limited to containers containing a number of units, marked by a card. When this container is withdrawn for further processing, the card is returned to the upstream work center - only then can the center produce.
* In Kanban software engineering, no work can be added to a pipeline until the existing work has been moved to the next pipeline.


In addition, production requires prioritization - complicated chains require more parts to be worked on in the correct order to avoid queue times. As a simple heuristic, prioritize batches by **time elapsed since its release** - the longer parts have been waiting, the higher the priority they get worked on.


### The Four Components of Processing Time


Each piece of material spends time from when it enters a plant to when it leaves:


* Setup time: the resource prepares itself to work on the part
* Queue time: the part waits for a resource while the resource is busy
* Process time: the part is being modified to become more valuable
* Wait time: the part waits for another part to be assembled together


All types of time add cost to the system and lower throughput.


**For parts going through bottlenecks, queue time is dominant. For non-bottlenecks, wait time is dominant.**


### Cutting Batch Sizes


Traditionally, larger batch sizes are seen as more efficient per part. However, this decreases agility and increases inventory.


Imagine cutting batch sizes in half, and the benefits that result:


* You’ll halve the work-in-process inventory, which will ease cashflow.
* You reduce queue and wait times for parts.
* You reduce lead time from order to delivery.
* One drawback: this will require more frequent deliveries from suppliers.


But wait - won’t cutting batch sizes increase setup time at non-bottlenecks? This isn’t really an issue. Remember, **an hour saved at a non-bottleneck is a mirage.** Reducing an hour at a non-bottleneck doesn’t increase throughput, because the bottleneck determines throughput.


(For what it’s worth, cutting batch sizes also decreases idle time, since non-bottlenecks are kept busier rather than waiting for the big batch upstream.)


### Appearance of New “Bottlenecks”


When you increase capacity at the bottleneck, you may start seeing shortages in non-bottleneck parts that hold up other parts of the chain.


While by reflex you might think this is a new genuine bottleneck, be wary - often production has so much extra capacity that it takes a *huge* increase in throughput before this really happens.


For example, in the plot of the *The Goal*, a non-bottleneck is producing two parts - part Y that goes through a non-bottleneck chain, and part X that goes through a bottleneck. If you focus the non-bottleneck entirely on part X, then you create a scarcity of the non-bottleneck parts Y - which creates an artificial bottleneck.


Instead, ideally you synchronize all parts that run through all chains so that the right number of parts reach the last step at the same time to meet market demand (with some buffer).


Similarly, **taking on more orders may reduce spare capacity on non-bottlenecks, depleting inventory in front of the bottleneck and starving it of work**.


### Virtuous and Vicious Cycles


As the protagonist of the narrative finds, productive practices can lead to virtuous cycles and increased competitiveness.


By adopting lean manufacturing principles like bottleneck alleviation, small batches, and Drum-Buffer-Rope systems, a **cascading series of benefits** happens:


* You improve throughput, lower inventory costs, and limit traffic jams.
* This decreases turnaround times.
* This in turn reduces cost per product (by spreading fixed costs over more products).
* Which allows lower prices and increases sales.
* You can also respond faster to the market.


In contrast, Goldratt points out how **poor practices can lead to aggravating policies** that cause further problems. Focusing on cost-accounting and local efficiencies:


* Causes full activation of resources to prevent idling.
* This increases inventory and causes longer queues for parts.
* This causes a greater backlog and missed deadlines.
* This in turn prompts earlier release of starting material (a natural reaction), which increases work-in-progress inventory and aggravates the situation.
* Also, this prompts people to ask for more capacity and increase batch sizes (for the sake of efficiency), which further increases inventory, causes traffic jams requiring more management attention.
* All of these symptoms decrease sales.


Part 6: Miscellaneous Notes
---------------------------

 ### Misleading Accounting Disguises Progress


Measurements like financial accounting should induce the organization to do what’s good for itself. But as you improve throughput, traditional accounting measures may make your situation look worse than it really is.


Examples:


* Inventory is usually marked as assets, and reducing inventory will show up as a loss in assets.
* Drum-buffer-rope will cause idle time at non-bottlenecks, thus decreasing local efficiencies.
* Consuming surplus inventory (beyond that determined by drum-buffer-rope) will decrease local efficiencies.
* Decreasing batch sizes increases setup time and overhead, thus increasing apparent cost-per-part.


However, these are usually temporary adjustments. Remember, **what really matters is the total throughput of the system - increase that, and you’ll be able to make more sales**. Over time you’ll enjoy lower inventory costs and faster lead times, which improve topline sales. The financials will look healthier in the long-term.


### Management Tips


The manager’s job is to answer three questions: “what to change?” “what to change to?” “How to cause the change?”


Don’t delude yourself into believing the problem doesn’t exist. Management speak can disguise real problems and goals. Why do people use it?


* It disguises bad news (“our margins are down, but we make up for it with improved operational efficiency, which will help us reach our cost opportunity.”)
* It’s a shibboleth that conveys belonging to a group and signals expertise.


If you successfully improve the bottleneck and increase capacity beyond market demand, a natural reaction of managers is to downsize the capacity. This punishes the workers who just helped the company improve, and makes the organization resist future improvement. Instead, to make better use of the now-increased capacity, encourage more sales to use the improved performance.


### Distilling Facts into Principles


Collecting too much information without identifying the **underlying intrinsic order** leads to false patterns and bad decision making.


Before the periodic table, it was unclear how one should understand the chemical elements. By color? State of matter? Instead, Mendeleev organized the elements first by atomic weight, then by reactivity (eg sodium and potassium behave similarly when thrown in water). This even allowed prediction of elements that didn’t yet exist.


To find the underlying intrinsic order, **start from simpler If-Then principles**. Only then can you question, “if this is true, what can I predict to be true?” Then test these predictions and continue testing the hypothesis. (Coachpilot note: This section felt a bit shoehorned in by Goldratt as a pedagogical item.)


Part 7: Plot Summary of The Goal
--------------------------------

 As an allegory, *The Goal* is explication of a philosophy with a fictional novel wrapper.


This has various effects beyond pure entertainment value. Portraying the protagonist’s struggle makes you empathize and absorb the teachings better. Unlikable characters stereotype critics of the philosophy (like Eddie, who doesn’t ever question the traditional way of doing things). Overcoming the struggle paints a vivid picture of how the strategy can work.


However, at times the dialogue and epiphanies in *The Goal* book can feel forced, and the conversations don’t sound natural.


Thus, we consider the plot to be a minor portion of the value of the book. Here’s the summary, for context:


#### The Problem


Alex Rogo is a beleaguered plant manager in a small manufacturing town. They’re in a bad situation: large backlog of orders, all orders are late unless expedited.


Company policies are to blame. The division’s goal has been to increase cost efficiencies, so they focus on local efficiencies of production (like the fallacy, “we have to keep the robots running at all times or else the cost per part will go up and we’ll never make back the cost.”). Large inventories accumulate, and they add robots without increasing sales.


Their entire division has 3 months to improve performance or it’ll be sold.


#### Trying to Find Solutions


He talks to his old physics professor Jonah throughout all this. Jonah feeds him insight piecemeal, and Alex uses it to solve each problem, only for another to appear.


Alex ponders the problem. Why didn’t adding robots increase throughput? Humbled, Alex is prompted to find the bottleneck of the plant.


On a boy scout hike, Alex realizes the fallacy of the balanced plant and how to identify and resolve bottlenecks.


At the plant, they identify two bottlenecks - the new robotic machine, and heat treatment.


But after identifying bottlenecks, it’s not clear how to increase capacity. They realize the bottleneck machine is idling at times because of union rules; also, the heat treatment inefficiently runs small loads.


They reorder the work queue so that the bottleneck is working only on the oldest unshipped orders. They clear the idle time with the union rep.


They run into an issue where the bottleneck doesn’t have upstream parts available. They learn the non-bottlenecks are working on non-bottleneck parts. They put red tags on bottleneck parts so that those always get highest priority.


#### Making Progress


They start filling their backlog and reduce their lead time. But it’s not enough to clear the backlog entirely.


* They add an extra outdated machine that will increase capacity at the bottleneck, albeit inefficiently.
* They start collecting better data about the performance at their bottlenecks.
* They load and unload at heat treatment immediately, letting workers idle there instead of letting the bottleneck idle.


New bottlenecks seem to emerge. It turns out they’re releasing too much upstream material and focusing on producing red bottleneck parts only, leading to a deficit of green non-bottleneck parts.


* They utilize a drum-buffer-rope system to limit the release of materials upstream to synchronize with the bottleneck.


They reduce batch sizes, which decreases their lead times. Sales increase as reputation grows.


Alex’s plant gets a 1000-unit million-dollar order to be delivered within two weeks. They initially consider it impossible, but they cut batch sizes again and offer to ship the 1000 units in 4 weekly shipments, starting 2 weeks from then. They make this happen.


#### Success at Last


Alex’s boss gets promoted to headquarters, and Alex becomes division manager. He gets tasked with finding out how to become a manager. He realizes he needs to learn to figure out problems for himself, rather than consulting Jonah.


Throughout all of this, there is a secondary storyline with Alex Rogo going through marital turmoil with his homemaker wife. The stress over losing the factory makes him miss dinner dates, they communicate poorly, and his wife leaves for her parents. Over time they reunite as Alex turns his factory around and gains clarity.


