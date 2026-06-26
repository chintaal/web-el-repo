Weapons of Math Destruction
===========================

1-Page Summary
--------------

 *[Weapons of Math Destruction](https://www.penguinrandomhouse.com/books/241363/weapons-of-math-destruction-by-cathy-oneil/)* by Cathy O’Neil details the insidious ways organizations use mathematical models to determine everything from interest rates on mortgages to prison sentences. A mathematical model is a simulation of a real-world event or situation, which is used to analyze and predict outcomes—companies and organizations use these models to set prices, target audiences, and make an increasingly large number of decisions.


According to O’Neil, **when people use these mathematical models without disclosing their methods or incorporating feedback, the models can produce dangerous results**. Specifically, O’Neil argues that dangerous mathematical models treat poor people worse than rich people, reinforce bias by lumping people into groups, and produce judgments that become self-fulfilling prophecies. *Weapons of Math Destruction* is O’Neil’s attempt to bring these issues to light.


O’Neil is a data scientist, professor, and journalist who has written extensively on issues in data science. *Weapons of Math Destruction*, published in 2016, is a *New York Times* best seller and winner of the [2019 Euler Book Prize](https://maa.org/programs-and-communities/member-communities/maa-awards/writing-awards/euler-book-prize).


Our guide will first define mathematical models, exploring the difference between normal, benign mathematical models and dangerous mathematical models (what O’Neil calls weapons of mathematical destruction, or WMDs). Then, we’ll describe the various negative effects that dangerous mathematical models produce. Finally, we’ll consider O’Neil’s recommendations on how to rein in dangerous mathematical models. Along the way, we’ll include further research and perspectives on data science and digital ethics.


### Benign Models and Dangerous Models


O’Neil notes that not all mathematical models are dangerous. When implemented responsibly, mathematical models can be powerful tools that enable organizations to make effective decisions that wouldn’t otherwise be possible. Below we’ll define mathematical models and briefly discuss their limitations before moving on to describe the traits of dangerous mathematical models.


#### What Are Mathematical Models?


According to O’Neil, **a mathematical model is a mathematical simulation of a real-world event**. Organizations use mathematical models to make predictions and decisions more efficiently than they would otherwise be able to when handling large amounts of data.


For example, suppose you recently adopted 100 cats, which you allow to freely roam your 100-acre property. To figure out where and when to leave food for the cats, you equip 20 of them with GPS collars to track their movements throughout the day. Based on the data from the collars, you estimate where the best places to leave food are—you’ve used data to create a simple mathematical model that simulates the movement of your cats without having to track all 100 cats.


(Coachpilot note: Mathematical models fall within the field of [data science](https://www.ibm.com/topics/data-science), which involves analyzing data, identifying patterns, and making predictions. Organizations increasingly rely on mathematical models with the explosive growth of *[big data](https://www.investopedia.com/terms/b/big-data.asp)*—vast amounts of information that organizations collect from sources like social networks, electronic check-ins, and internet searches. Companies use this information to determine things like your spending habits and consumer preferences, which they then use in various ways such as targeting you with relevant ads.)


O’Neil argues that **mathematical models are inherently reductive**. Real-world events and people are immensely complex, and it’s impossible to input every factor that influences them into an equation. Lacking all the information necessary to simulate an event flawlessly, mathematical models inevitably produce a few mistakes. Organizations that use mathematical models are aware of these limitations, but they nonetheless use mathematical models because they’re willing to accept the trade-off between accuracy and efficiency.


To return to our example, your mathematical model of cat movements will occasionally return inaccurate results. As any cat owner can tell you, cats do what they want, when they want, coming and going in ways that aren’t entirely predictable. However, you decide that it’s still worth it to feed the cats based on the information your model spits out, as it’s much more efficient than tracking down and feeding each cat each day—and as long as all the cats are getting enough food, there’s no harm done.


(Coachpilot note: Though, as O’Neil argues, mathematical models are reductive, the trade-off is often worth it because models can solve highly complicated problems, offer many benefits in various industries, and even save lives. For example, mathematical models [help keep miners safe](https://theconversation.com/mathematical-modelling-a-language-that-explains-the-real-world-131476) by predicting roof collapses, help governments prepare for and [respond to threats of infectious diseases](https://research.unimelb.edu.au/strengths/updates/impact/preparing-for-and-managing-pandemics-using-mathematical-modelling) such as Covid-19, and may be used to [address climate change](https://newn.cam.ac.uk/wp-content/uploads/2022/07/Maths1-Dabke_Oorvi.pdf).)


O’Neil cautions that in addition to their limited accuracy, mathematical models also have ethical limitations. **Mathematical models reflect the biases and incorrect assumptions of the people who make them.** Additionally, unlike humans, mathematical models are unable to factor in moral and ethical concepts like equality.


For example, a cat feeding model designed by someone who incorrectly assumed that cats spend most of their lives in trees would probably place food sources up high. Based on this model, you’d end up distributing food unfairly, placing it where only the most nimble and adventurous cats would have access to it, while their terrestrial siblings would be left to fend for themselves.


(Coachpilot note: What kind of biases might someone unknowingly include in a mathematical model? In *[Decisive](https://www.Coachpilot.com/app/book/decisive/1-page-summary)*, Dan and Chip Heath cite [four unconscious biases that compromise people’s decision-making](https://www.Coachpilot.com/app/book/decisive/1-page-summary#why-we-need-a-better-decision-making-process): 1) binary thinking, which is our tendency to consider only two options, 2) confirmation bias, which is our tendency to search for information that supports our beliefs, 3) status quo bias, which makes us averse to change, and 4) hubris, which makes us overly confident in our predictions.)


#### The Characteristics of Dangerous Mathematical Models


Now that we understand what mathematical models are, let’s consider the three characteristics that make them dangerous: They’re opaque, they don’t incorporate feedback, and they operate on a large scale.


##### Dangerous Models Are Opaque


According to O’Neil, **dangerous mathematical models don’t make their methods known to the public**. Often, the inner workings of these models are considered valuable proprietary information—and the companies that own these models closely guard this information. O’Neil argues that this lack of transparency makes it impossible for outsiders to critique a particular model as outsiders aren’t permitted to know how the model works.


Lack of transparency also makes it impossible for individuals to protest the way models judge them. For example, if a bank uses a mathematical model to decide to deny you a loan and refuses to explain how the model reached that decision, you’re left with no recourse except to look elsewhere.


(Coachpilot note: O’Neil’s argument about the lack of transparency in mathematical models echoes the ethos of the [open source movement](https://www.easytechjunkie.com/what-is-the-open-source-movement.htm). This movement promotes the transparent production and distribution of software, giving anyone access to the source code and allowing them to spot and fix bugs. However, some argue that [transparency alone isn’t enough](https://www.technologyreview.com/2022/04/27/1051472/the-problems-with-elon-musks-plan-to-open-source-the-twitter-algorithm/) to improve a product—without the proper context and expertise, users won’t be able to accurately interpret information. Similarly, making mathematical models transparent won’t guarantee that consumers will be able to improve them; they’ll also need to know how to make sense of what they’re seeing.)


By contrast, **good mathematical models make their methods transparent**, says O’Neil. By publicizing the data and methods they use to make their judgments, they open themselves to critique—if a method is obviously flawed or unfair, transparency allows outsiders to point out the flaw so it can be corrected.


Transparency is especially important in models that judge individuals, such as credit scores. Transparency allows consumers to understand the criteria their score is based on and the steps they can take to improve their score.


(Coachpilot note: While O’Neil argues that transparent mathematical models allow for flaws to be spotted and corrected, this doesn’t ensure that organizations will actually correct those flaws. The credit scoring system is an example—despite [studies citing the ways in which the system is flawed](https://www.nclc.org/wp-content/uploads/2022/09/Past_Imperfect.pdf) and [consumer complaints](https://www.consumerfinance.gov/data-research/consumer-complaints/search/?date_received_max=2022-07-29&date_received_min=2011-12-01&page=1&searchField=all&size=25&sort=created_date_desc&tab=List) about inaccuracies, [credit bureaus haven’t made significant changes](https://edition.cnn.com/2022/08/10/perspectives/equifax-credit-reporting/index.html). One reason may be that correcting flaws isn’t simple or straightforward and may have some unintended consequences. For example, [using alternative data such as rent payments for credit scores may backfire](https://www.cnbc.com/select/what-new-credit-scoring-reporting-system-could-look-like/) on renters in the event of a recession—they may struggle to make their rent payments on time, which would then have a negative impact on their credit scores.)


##### Dangerous Models Don’t Incorporate Feedback


The next defining characteristic of dangerous mathematical models is a failure to incorporate feedback. According to O’Neil, **good mathematical models are constantly incorporating feedback based on the accuracy of their predictions**. If their predictions are accurate, the model remains unchanged, but when errors are detected, the model is adjusted. By incorporating feedback, good models slowly become more accurate over time, as their equations and algorithms are tweaked to avoid replicating old errors.


By contrast, dangerous models don’t collect or incorporate feedback. Models that don’t collect feedback remain oblivious to their own errors. **If the original model includes bias, such models will continue to replicate that bias**, without their designers ever realizing what’s happening.


For example, suppose a news channel in Stockholm debuts a new weather forecasting model that boldly predicts 90-degree highs in the middle of winter. If it’s a good model, it’ll be tweaked over the next week as each of its predictions misses the mark. However, a dangerous model would simply be allowed to continue incorrectly predicting unseasonable highs and lows, without incorporating the results of those predictions into its algorithms.


(Coachpilot note: The process of incorporating feedback is much like the [Japanese concept of kaizen](https://www.reuters.com/article/idUSTRE6161RV20100208)—continuous, incremental improvement—that’s typically applied to manufacturing. In *[The Toyota Way](https://www.Coachpilot.com/app/book/the-toyota-way)*, Jeffrey K. Liker details how automotive company Toyota practices *kaizen* by [constantly seeking to improve the manufacturing process](https://www.Coachpilot.com/app/book/the-toyota-way#toyotas-lean-practices-at-the-em-genba-em): Workers stop immediately once they detect a problem, [zero in on the problem](https://www.Coachpilot.com/app/book/the-toyota-way#problem-solving-cycles-within-one-workstation), determine its root cause, and then fix it on the spot. By doing so, Toyota prevents other problems that may pile up as a result of the initial problem. Applied to mathematical models, *kaizen* can enable data scientists to detect errors in their early stages, address them, and prevent bigger problems from arising.)


##### Dangerous Models Operate on a Large Scale


The final characteristic of dangerous mathematical models is excessive scale. Good mathematical models are used at a reasonable scale, only in the contexts they were designed to simulate. When used within their designated contexts, good mathematical models often make accurate predictions, and when they fail, the harm they do is limited.


For example, imagine a mathematical model designed to predict your favorite color based on your shopping habits. Used within a reasonable context, this model might be used to present you with ads for clothing in your favorite color—such a model would be helpful to both you and the advertiser. And, if the model got your favorite color wrong, the only consequence would be presenting you with a blue dress instead of a red one.


By contrast, **dangerous mathematical models are deployed at massive scale, often far beyond the contexts they were originally designed for**. O’Neil says that when used in such broad contexts, even low rates of inaccuracy cause harm to many people, as even small fractions of massive numbers often represent sizable groups of people.


For example, imagine that researchers discover a slight correlation between favorite color and credit—people who prefer blue are found to be slightly more likely to pay their bills on time than those who prefer red. In response, banks start using the favorite color model to set interest rates for mortgages. Nationwide, people start paying different amounts for the same services, all because their favorite color supposedly corresponds to their reliability. As a result of being deployed at scale, far beyond its intended context, the favorite color model becomes dangerous.



> **Making Mathematical Models Antifragile**
> 
> 
> Mathematical models that become harmful when deployed at scale are what Nicholas Nassim Taleb might call *[fragile systems—predictive models that fall apart under big changes](https://Coachpilot.com/app/book/antifragile#how-variation-creates-stability)* such as scaling. In *[Antifragile](https://Coachpilot.com/app/book/antifragile)*, he writes that one way to minimize the harmful effects of models used at a massive scale is to perform an *acceleration of harm test*: Take the model and ask, “What if it’s wrong?” Change key assumptions incrementally and assess how it affects the results. If negative changes outpace positive ones, then the model ideally shouldn’t be used at scale. In other words, stress-test a model by pushing its assumptions to extreme or unexpected scenarios in order to see if the model breaks down or leads to harmful outcomes.
> 
> 
> For example, if a bank were to use mathematical models for loan approvals, it could test three assumptions: 1) the borrower’s income remains stable over time, 2) the economy remains stable and unemployment rates remain low, 3) credit scores accurately reflect a borrower’s creditworthiness. The bank would take each of these assumptions and ask “What if it’s wrong?” (For instance, what if the borrower’s income *doesn’t* remain stable over time?) By stress-testing each of these assumptions, the bank would be able to identify the vulnerabilities and limitations of the model and determine whether it’s a good model to use at scale.


### Dangerous Models Produce Dangerous Effects


Now that you understand the differences between good mathematical models and dangerous ones, let’s consider the impact dangerous models have on society. According to O’Neil, dangerous models disproportionately harm poor people, reproduce social bias, and make harmful self-fulfilling prophecies.


#### Dangerous Models Disproportionately Inflict Harm on the Poor


O’Neil argues that dangerous mathematical models tend to harm poor people while offering preferential treatment to rich people. It’s more efficient and cost-effective for institutions to automate the bulk of their interactions, so they use mathematical models to determine college admissions, sort through job applications, evaluate job performance, and calculate credit scores—all processes that favor wealthy people’s backgrounds and circumstances.


The result is that poor people often get poorer from their interactions with dangerous mathematical models, while rich people largely benefit from their interactions with the same systems. **Over time, this leads to increased income disparity and social inequality.** 


(Coachpilot note: While O’Neil argues that dangerous mathematical models disproportionately harm the poor, Matthew Desmond argues that *we* all play a part in perpetuating poverty. In *[Poverty, by America](https://www.Coachpilot.com/app/book/poverty-by-america/1-page-summary)*, Desmond argues that poverty in America persists because [it benefits many Americans to keep some of their fellow Americans poor](https://www.Coachpilot.com/app/book/poverty-by-america/1-page-summary#part-3-how-wealthy-americans-exploit-poverty): As consumers, we demand cheap goods and expect quick service and delivery of those goods, we buy stock in companies that exploit their workers, and we support housing rules that trap people in poor communities and, consequently, generational poverty.)


For example, algorithms that calculate credit scores are designed to predict a borrower’s ability to repay loans based on factors like loan repayment history, current debt levels, and income. Poor people, often with low scores due to unstable incomes, little credit history, or small financial missteps (such as late bill payments, which are common among those struggling financially), face higher loan interest rates or denial of credit, amplifying their financial struggles. Conversely, wealthier individuals often have long credit histories and enough resources for on-time payments, leading to high credit scores.



> **US Credit Scores Perpetuate Racial Inequality**
> 
> 
> Credit scores were created to prevent the sort of harm that O’Neil writes about—in theory, using mathematical models to crunch cold, hard numbers rather than having humans evaluate who’s creditworthy is a more objective approach. However, [the current system](https://www.bostonglobe.com/2022/05/30/opinion/where-credit-scores-come-why-they-dont-quite-add-up-can/)—which gives people a score ranging from 300-850 (with numbers above 700 generally considered good)—has been shaped by long-standing patterns of systemic bias and punishes people of color.
> 
> 
> The credit scoring system awards more points for things like home ownership and credit history—things that more often [tick the boxes of wealthier, white individuals](https://www.vox.com/the-goods/22736387/how-credit-scores-work-equifax-experian-transunion). For instance, the homeownership rate for white Americans is at 71.7% versus the [homeownership rate for Black Americans at just 47%](https://www.jchs.harvard.edu/blog/nearly-every-state-people-color-are-less-likely-own-homes-compared-white-households). This means people of color have lower credit scores, making it harder for them to obtain credit to buy homes and build a credit history to begin with. One study found that [Black and brown borrowers were given higher interest rates](https://fortune.com/2023/04/19/credit-scoring-pseudoscienc-perpetuates-consequences-of-slavery-segregation-finance-banks-diversity-king-bell/) for loans and that the denial rate for Black mortgage applicants in 2022 was 84% higher than that of white borrowers.
> 
> 
> Experts recommend a couple of [ways to improve the credit scoring system](https://www.forbes.com/advisor/credit-cards/from-inherent-racial-bias-to-incorrect-data-the-problems-with-current-credit-scoring-models/). First is to factor rent payments into credit histories—this could [boost renters’ credit scores by nearly 60 points](https://newsroom.transunion.com/alternative-data-such-as-rent-payment-reporting-bridges-the-gap-for-unscorable-consumers-and-increases-financial-inclusion-opportunities/). Another way is to consider *cash flow* (how money goes in and out of someone’s bank account during a specific period) to get a clearer picture of someone’s financial standing. This would be especially helpful to young people and immigrants who are just starting to build their credit histories.


#### Dangerous Models Reproduce Social Bias by Lumping People Into Groups


According to O’Neil, dangerous mathematical models tend to mete out identical judgments to large groups of individuals who share characteristics such as location, income level, race, and gender. This often results in the replication of human biases, as harsh judgments are meted out to people from a certain background or geographical area.


##### Dangerous Models Reach Biased Conclusions Based on Stand-In Variables


One way that dangerous models reproduce social bias is by using stand-in variables to make decisions. Stand-in variables (called proxies) are sets of data used to approximate another set of data that may be more difficult to obtain.


For example, suppose you’re feeling a bit nosy and want to estimate your neighbor’s annual income. Feeling too sheepish to ask them outright how much they make, you might make a judgment based on stand-in variables that are related to income, such as the model of their car or the size of their house.


(Coachpilot note: As mathematical models reflect those who create them, the proxies may come from the stereotypes that creators have in their heads. This use of stereotypes is what economist Daniel Kahneman calls the [representativeness heuristic](https://Coachpilot.com/app/book/thinking-fast-and-slow/part-2-4)—a mental shortcut wherein we estimate the likelihood of an event by comparing it to a prototype. In *[Thinking, Fast and Slow](https://Coachpilot.com/app/book/thinking-fast-and-slow)*, Kahneman writes that we tend to use representativeness to make sense of the world, even if it means [interpreting data to fit the narrative](https://Coachpilot.com/app/book/thinking-fast-and-slow/part-1-3#building-a-narrative-seeing-causes-and-intentions). The way to overcome this is to update beliefs and probabilities as new information comes in. In the example of your neighbor, you might learn that they work as a Google engineer, which gives you a better idea of their income.)


According to O’Neil, **stand-in variables are dangerous because they sometimes correlate with race, gender, income, and other social factors**. When mathematical models use such stand-in variables to make decisions at scale, it can lead the model to lump people into groups and enact bias based on these factors.


For example, a mathematical model might use your ZIP code to determine whether you’re a good candidate for a loan. By looking at the financial history of your neighbors, the model will make a judgment about how you’re likely to behave. If you come from a low-income neighborhood, such models may judge you to be a liability through no fault of your own.


(Coachpilot note: Using ZIP codes as proxies imports decades of racially biased housing policies into predictive models. In *[The Color of Law](https://Coachpilot.com/app/book/the-color-of-law/1-page-summary)*, Richard Rothstein explains how the government segregated cities by [constructing segregated public housing](https://Coachpilot.com/app/book/the-color-of-law/1-page-summary#public-housing-as-a-segregating-agent) beginning World War I, [enacting zoning laws](https://Coachpilot.com/app/book/the-color-of-law/1-page-summary#exclusionary-zoning-laws) that restricted African Americans’ property ownership in certain areas, and [denying financial support](https://Coachpilot.com/app/book/the-color-of-law/1-page-summary#federal-loan-discrimination) to Black families attempting to live outside African American neighborhoods.)


#### Dangerous Models Make Self-Fulfilling Prophecies


O’Neil asserts that the negative judgments made by dangerous mathematical models often turn into self-fulfilling prophecies. This is especially true of mathematical models that are used to predict your financial behavior. If mathematical models deem you to be financially unreliable, you may be unable to get a mortgage, a credit card, a car, or an apartment. These financial consequences make it difficult for you to improve your financial situation, leading to a vicious cycle, in which it’s impossible to overcome the negative judgment of a dangerous model.


(Coachpilot note: What can you do if you find yourself the victim of mathematical models predicting your financial behavior? Some companies now offer options, such as secured credit cards, to people in this situation. With a secured credit card, [you pay a security deposit up front, then borrow against that deposit rather than against a traditional line of credit](https://www.investopedia.com/terms/s/securedcard.asp). By essentially taking out micro-loans from yourself and paying them off, you prove your creditworthiness and build your credit score. This is one way to bypass the vicious cycle of unfair financial models.)


### How to Defuse Dangerous Models


In response to these negative effects, O’Neil proposes strategies industries and governments can take to limit the harm caused by dangerous mathematical models. O’Neil recommends monitoring and measuring the impact of mathematical models, regulating industry use of mathematical models, and setting more positive goals for mathematical models as opposed to targeting profitability above all else.


#### Measure Impact


O’Neil argues that you need to measure the effects of dangerous mathematical models before you can mitigate them. As we’ve learned, good mathematical models incorporate feedback, sharpening their algorithms based on previous results. Measuring the impact of dangerous models creates feedback that can be used to improve those models.


When measuring a mathematical model's impact, **consider whether the model’s judgments are fair**. Ask whether the model treats all individuals equitably or whether it produces judgments that either favor or punish some groups or individuals unfairly.


(Coachpilot note: To determine whether a mathematical model’s judgments are fair, we can take a page from [best practices in machine learning](https://www.brookings.edu/articles/algorithmic-bias-detection-and-mitigation-best-practices-and-policies-to-reduce-consumer-harms/), the branch of artificial intelligence that trains computers to mimic intelligent human behavior. These practices include having a third party conduct regular audits of input data and output decisions, and having collaborative work teams to address potential blind spots and have a more holistic view of a mathematical model’s impact.)


For example, if your company uses a mathematical model to sort through job applications, evaluate whether it’s favoring men or those with typically white names. Then consider refining the model so that it ignores names altogether and instead zeroes in on qualifications. (Coachpilot note: Here, too, is an opportunity to employ machine learning best practices. Companies that use a mathematical model to sort through job applications should [start with having diversity](https://www.brookings.edu/articles/algorithmic-bias-detection-and-mitigation-best-practices-and-policies-to-reduce-consumer-harms/) in the hiring team and the team designing the model, as well as diversity in the data used.)


#### Regulate Industry


O’Neil’s second recommendation for limiting the damage done by dangerous models is to impose regulations on industry use of mathematical models. Since data science is a relatively new field, there are few government strictures on how companies are allowed to use customer data. O’Neil argues that **increased regulatory oversight will help prevent companies from misusing mathematical models**.


Specifically, O’Neil supports mandatory transparency for companies that use algorithms. Transparency allows consumers to understand the criteria that they’ll be judged on. This increases fairness, as those customers will better understand what measures they can take to improve their standing.


Transparency also helps bring to light patently unfair processes, such as models that discriminate based on race or gender.


(Coachpilot note: O’Neil calls for mandatory transparency but doesn’t go into detail about *how much* transparency is enough. Some experts note that *[too much transparency can actually be detrimental](https://hbr.org/2018/07/we-need-transparency-in-algorithms-but-too-much-can-backfire)*: It can open a system up to exploitation, or it can further confuse consumers who can’t make sense of the lines of code or the huge amounts of data models are trained on. One way companies may be able to hit the transparency sweet spot is by using *[explainable AI (xAI)](https://insights.sei.cmu.edu/blog/what-is-explainable-ai/)*—systems that enable consumers to understand the output of algorithms. In the case of mathematical models, xAI can provide insights into how models arrive at specific decisions and [give individualized feedback](https://towardsdatascience.com/explainable-ai-the-key-to-open-black-boxes-4ad09e04d791) to consumers.)


O’Neil also proposes increased regulation around which data organizations are allowed to collect and sell. She notes that in Europe, many countries have adopted an opt-in model regarding data collection. Under such a model, none of your personal data can be collected and sold unless you opt-in to a given program.


(Coachpilot note: In 2018, two years after *Weapons of Math Destruction* was published, the European Union enacted the [General Data Protection Regulation](https://www.vox.com/recode/2019/12/10/18656519/what-are-cookies-website-tracking-gdpr-privacy), which requires websites to get users’ consent before collecting their data. Since then, most websites ask visitors whether they would like to accept “cookies”—small pieces of information that a website uses to remember information about users and their activity on the site.)


#### Set Different Goals


O’Neil writes that in addition to measuring impact and increasing regulation, organizations should optimize their models for fairness and social good and incorporate feedback to increase fairness over time. She says **companies should build mathematical models with values and ethical standards included in their decision-making processes**. Many of the problems produced by dangerous models occur because companies optimize models for profit alone.


(Coachpilot note: When did companies start prioritizing profits above all else? In *[What Money Can’t Buy](https://www.Coachpilot.com/app/book/what-money-cant-buy)*, Michael J. Sandel [traces it back to the political shift to the right in the 1980s](https://www.Coachpilot.com/app/book/what-money-cant-buy#the-rise-of-free-market-economics), when British Prime Minister Margaret Thatcher and US President Ronald Reagan were in power. Sandel argues that the two leaders were the leading proponents of neoliberalism—believing that reducing taxes on the wealthy and reducing the state’s role in the economy would lead to prosperity. This gave rise to free-market capitalism, which Sandel contends [corrupts our values](https://www.Coachpilot.com/app/book/what-money-cant-buy#markets-corrupt-our-values) by putting goods and services—such as health care and education—up for sale.)


For example, people who are strapped for cash and search online about food stamps might be served ads for high-interest payday loans. While these ads generate profits for the advertiser and the search engine, they do this at the expense of vulnerable consumers. In this case, regulation should look beyond the bottom line and factor in the ethics of such predatory practices.


(Coachpilot note: In addition to being targets of predatory ads, [low-income households are also easier targets for digital thieves](https://www.nbcnews.com/news/us-news/thieves-are-stealing-snap-funds-electronically-states-victims-never-ge-rcna60172). These thieves steal people’s data from benefit cards used by participants of the Supplemental Nutrition Assistance Program. These benefit cards aren’t legally protected from fraud in the way that credit and debit cards are, so benefit cardholders typically don’t get reimbursed.)


Exercise: Reflect on Your Experience With Mathematical Models
-------------------------------------------------------------

 O’Neil writes that dangerous mathematical models (those that are opaque, don’t incorporate feedback, and are deployed on a large scale) produce dangerous results. They disproportionately harm poor people, reproduce social bias, and lump people into groups.


