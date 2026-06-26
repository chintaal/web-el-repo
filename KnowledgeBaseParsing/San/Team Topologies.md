Team Topologies
===============

1-Page Summary
--------------

 *Team Topologies*,by Matthew Skelton and Manuel Pais, is a manual for restructuring your organization’s approach to software design. The authors argue that by dividing your workforce into four types of teams, you’ll set your organization up to produce internal software that helps your organization communicate and work efficiently, as well as software products that provide these same advantages to customers. Skelton and Pais argue that you should focus on team design because of a principle called Conway’s Law, which states that a piece of software’s architecture will mimic the structure of the team that produced it.


Skelton and Pais are software engineers, consultants, and the authors of multiple books on software and team design. Published in 2019, *Team Topologies* is their attempt to synthesize many different schools of thought in software engineering. In doing so, they offer a powerful schematic you can apply to team design at your organization.


In our guide, we’ll first consider Conway’s Law and its implications for the design of your teams. We’ll then move on to discuss the four team types recommended by Skelton and Pais. Finally, we’ll look at Skelton and Pais’s recommendations for how your teams should interact with each other. Throughout, we’ll offer commentary that supplements the *Team Topologies* approach with other key team management ideas, as well as address potential shortcomings of this approach.


### Use Conway’s Law to Set Up Successful Teams


In this section, we’ll examine Conway’s Law in greater detail to give you a better understanding of how it shapes Skelton and Pais’s approach to team design. Then we’ll look at the two main strategies they recommend for using Conway’s Law to build strong teams. Specifically, **they recommend that you create autonomous teams and assign those teams the right amount of work**.


#### Conway’s Law


Introduced by computer programmer Melvin Conway in 1967, Conway’s Law states that the software a team produces will mimic the structure of the team. For example, a team that is socially isolated from the rest of your organization might produce software that makes it difficult for members of different teams to share information with each other.



> **Use Conway’s Law to Set Helpful Deadlines**
> 
> 
> In addition to shaping the work output of individual teams, Conway’s Law also has implications for time management practices at your organization. The book that popularized Conway’s Law, Fred Brooks’s *[The Mythical Man-Month](https://www.Coachpilot.com/app/book/the-mythical-man-month)*, argues that [setting accurate estimates for how long a project will take actually helps speed the project to completion](https://Coachpilot.com/app/book/the-mythical-man-month#part-3-managing-time) and improves product quality.
> 
> 
> When employees are given appropriate deadlines, they won’t make errors while rushing to finish, and they won’t have too much time to focus on unimportant distractions either. In accordance with Conway’s Law, appropriate deadlines allow them to produce software that is complete and polished, but not burdened with unnecessary features, which in turn means your customers will be more satisfied, and your products will need less maintenance post-release.


Because of the link between team design and software design that Conway’s Law implies, **Skelton and Pais assert that the best way to improve the quality and efficiency of your organization’s software is to focus on team design**. They refer to this approach as an inverse Conway maneuver.


Specifically, Skelton and Pais argue that when you create organized teams with clear responsibilities, those teams will produce software that is sturdy, well-organized, and easy to use. The reverse is also true—when your teams are plagued by disorganization and communication issues, they will produce difficult, disorganized software.


(Coachpilot note: While Skelton and Pais argue that it’s best to use Conway’s Law to shape your workforce, recent research suggests that this isn’t always the case. Specifically, experts argue that [when you work with rapidly evolving technologies that you don’t yet fully understand, adhering to Conway’s Law can lead your organization's lack of knowledge to become ingrained in its systems](https://www.hbs.edu/ris/Publication%20Files/16-124_7ae90679-0ce6-4d72-9e9d-828872c7af49.pdf). In cases like these, experts recommend that your organization focus on seeking new knowledge from outside sources in order to stay up-to-date and avoid creating software based on dated beliefs.)


Now that we have a better understanding of Conway’s Law, let’s look at some strategies for taking advantage of its positive effects at your organization.


##### Create Small, Long-Term Teams


Based on Conway's Law, **your first priority should thus be to create strong teams that can operate autonomously**, without having to refer back to management or other teams for guidance.


Skelton and Pais argue that autonomy is important because it helps your organization break up monoliths, which are large pieces of software that rely on a single interface and database of code to provide many functions. When teams aren’t autonomous and work too closely together, the software they create will be tightly coupled and rely on shared code, which means problems with that code will cause delays for many of your teams. By contrast, autonomous teams produce software that only relies on their own code, which makes it relatively immune to these kinds of problems.


(Coachpilot note: In addition to relying on their own code, [autonomous teams may also create knowledge advantages that help your organization break down monoliths](https://greeeg.com/en/issues/monolith-vs-microservices-teams-services-autonomy). In making your teams autonomous, be sure that each team includes individuals with knowledge of any core systems that are used in projects across your organization. This will limit their reliance on other teams, and over time will allow them to develop their own autonomous versions of these systems.)


To encourage autonomy, your team assignments should be long-term. Skelton and Pais note that newly formed teams may take as long as three months to develop an effective workflow. By contrast, teams that have more experience working together are able to hit the ground running on new projects.


(Coachpilot note: Not only do new teams take a while to hit their stride as a whole, small changes within your teams can also impact efficiency. Some writers argue that [the addition or removal of a single member on a particular team will destabilize the team](https://zenexmachina.com/long-lived-agile-teams-are-they-still-practical-in-a-covid-world/) and cause a drop in productivity. While you may sometimes need to move individuals around due to personal conflicts or other reasons, you should only do it when absolutely necessary.)


Additionally, long-lasting teams are more able to take ownership of their software projects. When one of your teams develops a product throughout its entire lifespan, they become experts in that product. This encourages your teams not to opt for quick, sloppy fixes, as they know it’ll be their job to deal with the resulting chaos down the line.


(Coachpilot note: This relationship between autonomy and professional responsibility is not unique to software engineering. Studies in nursing have shown that [increased autonomy increases ownership of patient care among nurses and increases overall job satisfaction](https://onlinelibrary.wiley.com/doi/full/10.1111/jonm.13282).)


Furthermore, you should limit your teams to 10 or fewer individuals. Smaller teams increase autonomy by allowing your team members to better understand each other’s strengths and weaknesses. This deeper level of understanding helps your teams to be more efficient and self-sufficient. As evidence for this, Skelton and Pais reference Dunbar’s number, which is the biological limit on how many people human beings can deeply know and trust. Similarly, when grouping multiple teams together on a project, try to only involve at most two teams to avoid going past Dunbar’s number.


(Coachpilot note: While Skelton and Pais rely heavily on Dunbar’s number as evidence for the superiority of small teams, some studies argue that [there’s no cognitive limit to the number of relationships humans can manage](https://royalsocietypublishing.org/doi/10.1098/rsbl.2021.0158#:~:text='Dunbar's%20number'%20is%20the%20notion,other%20individuals%20in%20the%20group.) and that Dunbar’s number rests on weak scientific evidence. These studies note that Dunbar’s number is based on extrapolations from research on nonhuman primates, which may not accurately map onto human subjects. Not only this, but in primates, group size was limited by factors such as predation and sexual competition, not cognition.)


##### Assign the Right Amount of Work


As with team size, the authors argue that you should limit **team responsibilities so that individual teams don’t end up overwhelmed**. When you give teams too many things to think about at once, productivity and quality suffer. This drop in quality occurs because your teams can’t become experts in any one area when they’re forced to divide their attention among many different tasks. Software products produced by teams that are overwhelmed and lack expertise reflect this via Conway’s Law. These products will lack polish, and they may include a variety of features that aren’t fully fleshed out and don’t work as well as they could have if work had been more appropriately divided.


(Coachpilot note: When it’s time for you to determine exactly how much work a team can handle, consider how long each team member has been with your organization. Some argue that [seasoned employees can accomplish two to three times as much work as new hires in the same time frame](https://www.leadingagile.com/2011/05/determining-how-many-task-hours-in-agile-a-team-can-accomplish/). Being mindful of these limitations can help you appropriately adjust your expectations for new employees and veterans alike.)


To keep teams from getting overwhelmed, consider the *cognitive load* when assigning tasks, or the amount of mental energy the task requires. The authors argue that more complex problems create a greater cognitive load on a team compared to relatively simple problems, so even your strongest teams can probably only handle one or two complex problems at a time.


(Coachpilot note: In your effort to reduce cognitive load on your teams, it may also be worth considering the environment your teams work in. Specifically, studies have shown that [excessive noise in the office increases cognitive load and negatively impacts performance](https://bmcpsychology.biomedcentral.com/articles/10.1186/s40359-019-0349-1#:~:text=Cognitive%20load%20is%20caused%20by,further%20increased%20by%20working%20conditions.). To avoid these negative effects, consider creating quiet workspaces within your offices, making use of “do not disturb” signs, and establishing clear rules around noise levels in the office.)


To assign the right amount of work, the authors recommend two strategies:


**1) Divide work along software boundaries.**


If you’re struggling to break down software into the right size pieces for your teams, Skelton and Pais recommend looking for **software boundaries (or what the authors call “fracture planes”). These are naturally occurring splitting points between different parts of a piece of software**.


(Coachpilot note: Skelton and Pais’s suggestion to look for boundaries to break software into smaller pieces is based on the assertion that monoliths will always slow your organization down. However, some authors believe that under the right conditions, [monoliths can function just as efficiently as microservices](https://codeopinion.com/splitting-up-a-monolith-into-microservices/). These authors argue that boundaries within a monolith that allow teams to take responsibility for their own projects can also be an effective way to assign work to your teams.)


One possible boundary you can use to break up software projects is the different domains of your business. For example, an airline includes many domains, such as logistics, booking, and rewards programs. By decoupling your booking software from your logistics software, you enable the teams in charge of each service to evolve their software toward the more specialized needs each service requires.


As Skelton and Pais note, rate of software change is also a natural software boundary. When simple, flexible products and complicated systems that change more slowly develop together, the complicated system will limit the simple one’s progress. By splitting these areas into different domains, the teams responsible for each project are free to work at the pace that best suits their project.


(Coachpilot note: In addition to considering business domains and rates of change as software boundaries, [experts recommend that you examine your current software architecture and look for problem areas](https://martinfowler.com/articles/break-monolith-into-microservices.html) that bottleneck the progress of multiple teams. By identifying pieces of software that many teams depend on and breaking them down so that each team has control over the software it needs, you can help free your teams from wait times and increase their autonomy.)


Feel free to try to identify the most natural set of boundaries for your organization. It may be one of the types listed here, or it might be something you come up with yourself. Any set of boundaries will work so long as they help your teams to operate autonomously without being overburdened.


(Coachpilot note: The most natural sets of boundaries you can use to divide up projects are often [the skill and experience levels of your teams](https://distantjob.com/blog/delegate-authority/). Rather than looking to software boundaries to assign work, this approach suggests you look at your human resources first, and adapt each team’s workload to be a good fit for their capabilities, ensuring that no team is assigned problems it isn’t equipped to handle.)


**2) Assign work based on your organization’s long-term goals, not individual problems.** Skelton and Pais note that your teams should focus on bigger, longstanding projects because those projects have the biggest impact on your organization’s overall success. By contrast, when teams are frequently reassigned based on short-term problems, they can become overwhelmed, which leads to production delays.


For example, suppose your company wants to release its new exercise tracking app next month. However, the team in charge of the new app’s web features gets pulled away during the final stretch to fix bugs in the old version of the app. Ultimately, because this team wasn’t able to focus on the more important task, the release of your new app gets delayed another month.


(Coachpilot note: To ensure that your organization is looking at the big picture while remaining flexible enough to respond to problems as they occur, it may be helpful to divide your workforce between these two ideals. [Many organizations promote experienced engineers into a software architecture role](https://www.ringsworld.com/what-difference-between-developer-and-architect), in which they’re less responsible for writing code and instead focus on overseeing the long-term development and success of an organization’s software projects.)


### The Four Types of Teams


Now that you know how individual teams should look, let’s consider the four types of teams (or “team topologies,” as the authors call them) that Skelton and Pais recommend creating: **stream-aligned teams, educating teams, niche problem teams, and infrastructure teams**.


As Skelton and Pais assert, these team types are designed for your organization to benefit from Conway’s Law as much as possible. Each type of team works autonomously on its own projects, ensuring that every team takes ownership of the software it produces, while also preventing monoliths from forming.


#### Stream-Aligned Teams


The primary team type is the stream-aligned team. **A stream-aligned team handles every aspect of a single product** produced by your organization. This product could be anything: a specific microservice, a mobile application, or something more nebulous, such as innovating ideas for new software. According to Skelton and Pais, each stream-aligned team should have the authority to take full ownership of its projects from development to delivery and beyond.


(Coachpilot note: Skelton and Pais’s term, “stream-aligned team,” references the concept of flow, which is the idea that a piece of software should move through the development process to the consumer with as few interruptions as possible, like a flowing river. In software development, [maximizing flow means minimizing the number of handoffs between teams](https://blog.planview.com/what-is-flow-and-why-it-matters/) a piece of software goes through in this process. Skelton and Pais’s stream-aligned teams attempt to solve this problem by making a single team responsible for a single piece of software at every stage in its development.)


Because your stream-aligned teams handle both development and delivery, they’re able to receive feedback on their products and use it to improve the quality of their fixes and updates. This allows them to seamlessly address problems as they occur, rather than sending them off to another team and waiting for a response.


(Coachpilot note: To make sure that your teams are able to respond to new feedback seamlessly, [experts recommend including operations specialists on your development teams](http://radar.oreilly.com/2012/06/what-is-devops.html). By including team members with experience running live services, you’ll improve each team’s ability to keep their software running smoothly.)


Due to the demands of handling so many different tasks, you should make sure each of your stream-aligned teams includes individuals who have different skills. This enables your teams to react to a wide variety of problems without needing to seek help from other teams. As Skelton and Pais note, diverse teams can come up with creative solutions more quickly than relatively homogenous teams.


(Coachpilot note: In addition to bringing varied skill sets and creative solutions, [diverse teams may also have an increased ability to focus on facts and accurately assess information](https://hbr.org/2016/11/why-diverse-teams-are-smarter). By bringing multiple perspectives together on one team, you’ll create teams that are more likely to spot both problems and solutions that other teams might miss.)


Because they produce and deliver all of your organization's products and services, Skelton and Pais consider stream-aligned teams to be the most important type of team. These teams are so important that the purpose of the other three types of teams is to support them.


(Coachpilot note: Since stream-aligned teams are so important, it can be helpful to ensure they’re supported from within, not just by other teams. To ensure that your stream-aligned teams have all the internal support they need, [consider including management professionals on each stream-aligned team](https://itrexgroup.com/blog/software-development-team-structure/#:~:text=A%20typical%20software%20development%20team%20structure%20includes%20a%20business%20analyst,well%20as%20a%20DevOps%20engineer.) in addition to developers. Team members with management skills can help motivate your stream-aligned teams and delegate tasks to different team members for increased efficiency.)


#### Educating Teams


Moving on from stream-aligned teams, **educating teams (or as the authors call them, “enabling teams”) are charged with researching new skills and technological advancements and sharing that knowledge with other teams** in your organization. By keeping other teams informed, educating teams help keep your organization efficient and up-to-date.


(Coachpilot note: Creating educating teams can contribute to a broader culture of ongoing education and learning in your organization. Since the 1990s, [fostering learning internally has become an increasingly popular strategy](https://hbr.org/2008/03/is-yours-a-learning-organization) for staying competitive in rapidly changing markets. Experts argue that in addition to practices such as creating educating teams and programming, it’s important that you reinforce a learning culture by using your role as a leader to foster dialogue and debate.)


Skelton and Pais note that as opposed to dictating practices to other teams, your educating teams should focus on giving (usually stream-aligned) teams the skills and information they need to determine their own best practices.


(Coachpilot note: It’s important that your educating teams focus on teaching skills instead of dictating practices because, as Marcus Buckingham and Ashley Goodall argue in *[Nine Lies About Work](https://Coachpilot.com/app/book/nine-lies-about-work/1-page-summary)*, [top-down goal setting in the workplace often backfires and leads to decreased productivity](https://Coachpilot.com/app/book/nine-lies-about-work/1-page-summary#lie-3-dictating-company-goals-stimulates-performance). This happens because goals and practices dictated by outsiders often don’t relate to a team’s established day-to-day workflow. Instead, allow teams to determine their own goals and practices, and bring in educating teams to help them build the skills to achieve those goals.)


As Skelton and Pais argue, you should encourage your educating teams to focus on a single, specialized knowledge area instead of researching new technologies in general. By focusing on a single subject, your educating teams will be able to develop a higher level of expertise, which they can in turn share with other teams that encounter specialized problems.


For example, suppose a stream-aligned team at your organization is developing a mobile time tracking app for your employees to use. While in the final stages of putting the app together, you could encourage them to draw on the expertise of an educating team that specializes in mobile user experience (UX) design. By working together, the two teams can share skills and make sure the end product is as polished as possible.


(Coachpilot note: While Skelton and Pais suggest that specialized teams with high levels of expertise make the best educating teams, research suggests that [experts don’t always make great educators](https://www.linkedin.com/pulse/why-experts-dont-make-best-teachers-dave-mcalinden). Experts may often leave out bits of information that they assume novices already know, in a phenomenon known as [the Curse of Knowledge](https://hbr.org/2006/12/the-curse-of-knowledge). To help keep your educating teams from falling into this trap, consider holding formal training sessions to help the members of these teams gain the skills they need to communicate their expert knowledge and grow as educators.)


Because your educating teams have no software projects of their own to attend to, they will often have more time to research and develop new skills than your stream-aligned teams. This surplus time often allows a single educating team to attend to the needs of multiple stream-aligned teams.


Once one of your educating teams has passed its expertise on to another team, that team will no longer require the educating team’s assistance to function. According to Skelton and Pais, depending on the scope of the project, this process may be a quick knowledge transfer, or a long-term partnership.


(Coachpilot note: To ensure that educating teams retain enough mobility to go where their help is most needed, experts recommend planning limited interactions between educating teams and your other teams. Specifically, [experts recommend that educating teams only provide assistance the first few times another team works with a new system](https://www.scaledagileframework.com/organizing-agile-teams-and-arts-team-topologies-at-scale/#:~:text=Enabling%20Teams,-The%20tools%20and%20techniques%20for) or concept. If the team being educated still struggles to operate the new system after a few sessions, it may be a sign that it’s too complex to be added to their workload. When this happens, you should consider limiting cognitive load by delegating the new system to a new team.)


#### Niche Problem Teams


The third type of team, **niche problem teams (or as Skelton and Pais call them, “complicated-subsystem teams”) work on tasks that require mastery of specialized knowledge to complete**. Whereas stream-aligned teams are generalists that manage multiple fields within a single stream (such as development and operations), niche problem teams solve problems that would otherwise bottleneck another team’s progress, such as managing complicated mathematical algorithms or dealing with audio and video processing.


(Coachpilot note: When creating specialist teams to deal with niche problems, it’s important that you consider the relationship between specialization and familiarity within a team. Studies have shown that [specialist teams work more efficiently when there’s a high level of personal and technical familiarity among team members](https://pubsonline.informs.org/doi/full/10.1287/orsc.2020.1376). Because of this effect, you should try to build niche problem teams from people who have worked together in the past and, as suggested earlier, give these teams a long time to work together, so they can reap the benefits of increased familiarity over time.)


As opposed to educating teams, which exist to provide your teams with widely useful new skills, niche problem teams should be deployed when there isn’t much benefit to educating teams teaching another team the skills needed to solve a particular problem.


For example, suppose your organization wanted to include a voice recognition feature in your mobile app. A feature like that would require audio engineering knowledge that may not have many other applications in your organization. Because of the specialized nature of this feature, you’d want to create a niche problem team to manage it—it wouldn’t be worth your time to teach a stream-aligned team audio engineering skills that they won’t have any other use for at your organization.


(Coachpilot note: Making use of niche problem teams when a skill isn’t widely applicable can help you avoid over-specialization in your organization. Experts argue that [employing too many specialists can limit creativity and slow down progress](https://www.forbes.com/sites/abdoriani/2022/04/13/generalist-vs-specialist-teamshow-to-build-a-highly-creative-startup/?sh=468bd5c2658d), especially in the early stages of product development. By using niche problem teams, you can limit the time and opportunity costs of training specialists, thereby keeping your teams flexible and protecting their creativity.)


As with educating teams, your niche problem teams should prioritize different projects and tasks based on their assessment of the most pressing needs of the other teams. Due to the relatively rare nature of such complex systems, you generally won’t need to develop many niche problem teams.


(Coachpilot note: To avoid creating too many niche problem teams, encourage your other teams to solve problems on their own whenever possible. Thanks to the internet, [there are near endless resources for struggling software engineers](https://dev.to/parkrooben/when-should-you-ask-for-help-tips-from-a-senior-developer-2mph#:~:text=If%20you've%20tried%20searching,re%20on%20the%20right%20page.) to share solutions and fixes with each other. You should only consider deploying a niche problem team when one of your teams is stuck on something, *and* they’re also unable to source a solution online.)


#### Infrastructure Teams


Skelton and Pais’s final team type, **infrastructure teams (or as the authors call them, “platform teams”) produce and maintain the infrastructure and services that all of your teams use to communicate** with each other and perform tasks. Examples of these kinds of services include your internal security tools, remote work applications, cloud storage solutions, and internal network design.


Your infrastructure teams should focus on producing interfaces that are easy for the other teams to use, which will in turn help those teams to work more efficiently. Infrastructure teams can accomplish this by creating easy-to-read webpages and manuals that help other teams make effective use of their infrastructure.


(Coachpilot note: When your infrastructure teams create easy-to-use platforms, [you increase engineer efficiency and improve employee retention](https://medium.com/@bastianbuch/what-is-a-platform-engineering-team-and-why-do-we-need-them-99731a75071b#:~:text=In%20a%20nutshell%2C%20a%20platform,help%20write%2Ftest%2Frun%20code). By creating a more streamlined developer experience throughout your organization, platform teams are able to positively impact company culture, which in turn increases workplace satisfaction and gives your organization a competitive edge in keeping talent.)


The authors say that in addition to ensuring ease of use, your infrastructure teams should focus on making their products as reliable as possible, as these products are often used internally across many teams. Due to the effects of scale, even small infrastructure bugs can cause delays across your organization.


(Coachpilot note: One of the most important reliability factors for your infrastructure teams to consider is downtime. According to some estimates, [an hour of downtime at a large firm can cause losses of as much as $1 million](https://www.ibm.com/downloads/cas/A856LOWK#:~:text=ITIC's%202021%20Hourly%20Cost%20of,%28SMEs%29%20and%20large%20enterprises.). To avoid losing out on revenue, encourage your infrastructure teams to patch services without downtime whenever possible and to intensively stress test new features before deployment to avoid surprise outages.)


To avoid wasting resources on unnecessary features, Skelton and Pais suggest instructing your infrastructure teams to create the simplest possible infrastructure that meets your organization’s needs.


(Coachpilot note: Depending on your organization’s needs, your infrastructure teams should consider the simplicity of low-code and no-code development platforms. Low-code platforms are exactly what they sound like—[by using visual tools, these platforms make it easier for individuals without much coding experience to create and edit software](https://www.techtarget.com/searchsoftwarequality/definition/low-code-no-code-development-platform). If your organization is just getting started and doesn’t yet employ many veteran programmers, your infrastructure teams can deploy low-code platforms to help your other teams operate efficiently until they have more experience.)


If your infrastructure software becomes large enough, you may need to assign several teams to maintain and expand it. You can use the other team types to your advantage here. Treat your infrastructure like any other product and assign stream-aligned, educating, and niche problem teams as needed. At times, you may even need to create additional infrastructure teams to work on smaller pieces of software within your overall infrastructure.


(Coachpilot note: As you split responsibility for your infrastructure among multiple teams, responsibility for the user experience also gets distributed. This distribution of responsibility can sometimes lead to negligence. Journalists have noted, for instance, that [rapid growth at Facebook led the company to ignore privacy and moderation issues](https://www.ft.com/content/be723754-501c-11e9-9c76-bf4a0ce37d49) that have plagued the platform for years. To avoid this type of issue, when splitting responsibility for infrastructure, be sure that each infrastructure team includes someone tasked with preserving and improving the user experience.)


#### When Is It Time to Reassign Teams?


Skelton and Pais note that it’s fairly easy to sort your workforce into the team types to suit your organization’s present needs. However, **as your business grows, new priorities and problems will emerge that may require you to reassign teams**. Sticking to old team designs when your organization’s needs have changed can hamper your organization’s productivity.


(Coachpilot note: One sign that your team designs are outdated is dissatisfaction within the teams. When employees feel underutilized, they lose satisfaction in their work, and [in extreme cases, they may even leave the organization](https://medium.com/codex/how-to-know-when-to-switch-teams-3b2c0189d176). In situations like these, reassigning teams will not only increase productivity, it’ll also stop your organization from losing good employees by providing them with new challenges to explore.)


The most common reason you’ll have to reassign teams will be when a particular system has grown too large for one team to handle. According to Skelton and Pais, you’ll know if a system is too large for a single team if other teams are frequently waiting on a single team to respond to requests and solve problems. Once you’ve identified this problem, you can reallocate employees into multiple teams that handle different elements of the system, including infrastructure and niche problem teams as necessary.


(Coachpilot note: You may also have to reassign teams when software projects fail. According to experts, [only one-third of new software projects successfully achieve their original goals](https://intellisoft.io/when-should-you-change-a-development-team/). Software projects can fail for all kinds of reasons—developer inexperience, unrealistic goals and deadlines, and poor direction from management are all common reasons. When a software project fails, try to determine what went wrong and correct it in your new team assignments. For instance, if the issue was lack of experience, create a new team that includes more experienced engineers.)


### Three Modes of Interaction Between Teams


Now that we’ve identified the four types of teams, let’s consider the most productive ways for those teams to interact with each other. According to Skelton and Pais, there are three main ways your teams should interact with each other: **cooperation, guidance, and the consumer-provider model**.


(Coachpilot note: In addition to interacting with each other, your teams can also solve problems by interacting with your customers. [Customers can be valuable sources of feedback](https://shortcut.com/blog/5-ways-to-enable-cross-team-collaboration), providing outside perspectives that can help your teams tune the user experience.)


Skelton and Paid argue that it’s important to explicitly define interactions among your teams because if one team needs to communicate with too many other teams to get work done, it can lead to delays. You should only encourage teams to interact when it improves the speed and quality of the work being done.


(Coachpilot note: To avoid the costs of unnecessary interactions, it may be helpful to [explicitly state which projects will require interaction and which projects will not](https://www.glasscubes.com/improve-cross-team-collaboration/). This way, you can be sure that your teams will only interact in situations in which you know that your organization stands to benefit.)


While interaction modes should be well-defined, it’s important to note that these modes are not rigid, as your teams will often need to switch modes as their relationships and projects evolve.


#### Cooperation


The first mode of interaction is **cooperation (or as Skelton and Pais call it, “collaboration”), which occurs when two of your teams come together to work on a shared project**. As Skelton and Pais argue, your organization can use cooperation to generate new ideas and ways forward by allowing two teams to work on the same project without having to wait on each other. However, you shouldn’t allow more than two teams to cooperate on a single project. When you bring too many teams onto a project, you increase the amount of time spent coordinating and reduce efficiency overall.


(Coachpilot note: In addition to generating new ideas, [cooperation can also increase morale and contribute to a positive work environment](https://www.teamwork.com/blog/cross-functional-collaboration/) at your organization. Cooperation allows multiple teams to get to know each other and increases team spirit by bringing many individuals together to work toward common goals. Over time, this can create cohesion in your organization, as through multiple iterations your teams will get a better sense of the organization’s big picture.)


According to Skelton and Pais, cooperation allows different teams to bring their various skills and approaches to a shared problem. If you notice that a team is working on a problem that extends beyond its areas of expertise, it may be helpful for them to cooperate with another team with complementary skills. Cooperation also serves as a powerful opportunity for members of both teams to share skills that will increase their autonomy after their cooperation ends.


(Coachpilot note: Cooperation between teams builds skills and practices that may be useful for other teams in your organization’s future. To capitalize on this, [encourage cooperating teams to extensively document their work](https://www.shakebugs.com/blog/software-team-collaboration-best-practices/#Maintaining_comprehensive_documentation), especially any new solutions or work practices they establish. This way, if those skills or solutions become relevant to another team later on, they’ll be able to quickly access that information.)


For cooperation to be successful, you should encourage both teams to take full responsibility for their shared project. Your teams may cooperate more or less closely depending on how intertwined their projects are. At times, your teams will remain more distinct, offering each other unique knowledge and perspective. At other times, teams might more fully merge, acting as a larger team with many hands working toward one goal.


For example, suppose the team that works on your app’s content algorithm wants to cooperate with the UX team to innovate novel ways of presenting content to app users. This shared goal requires heavy use of both teams’ products, so these teams would likely need to cooperate closely. By contrast, if your UX team needed to cooperate with the team charged with your app’s security features, they likely wouldn’t need to merge as fully, as their respective projects are more distinct from each other.


(Coachpilot note: To encourage both cooperating teams to take responsibility for a shared project, you should provide shared incentives that they must work together to achieve. In *[The Five Dysfunctions of a Team](https://Coachpilot.com/app/book/the-five-dysfunctions-of-a-team/1-page-summary)*, author Patrick Lencioni recommends [setting goals across both teams and rewarding both teams](https://Coachpilot.com/app/book/the-five-dysfunctions-of-a-team/1-page-summary) for meeting these shared performance goals. By creating these shared rewards, you’ll encourage each team to prioritize shared results over the team’s individual interests.)


Because of Conway’s law, Skelton and Pais note that software produced by two of your teams working in cooperation will result in architecture that splits operational responsibility between the two teams. This blurring of boundaries can cause cumbersome monoliths to form if you leave it unchecked. To prevent monoliths from forming, when it comes time to actually deploy a piece of software, you should encourage one team to take sole ownership of the project from that point onward.


(Coachpilot note: When deciding which of the two cooperating teams should take ownership of the final product, [you should give control to the team that is best equipped to manage the software going forward](https://techbeacon.com/enterprise-it/microservices-containers-operations-guess-whos-responsible-now). Often, one team will be more technically qualified than the other in terms of professional experience and skills. If not, you should consider which team originally owned the project, as they’ll likely be more invested in its continued success.)


#### The Consumer-Provider Model


Skelton and Pais’s second mode of interaction is the consumer-provider model. **In the consumer-provider model (or as the authors call it “the x-as-a-service model”), one team uses a software product provided to them by another team**. This model increases efficiency by preventing your teams from wasting time on problems that other teams have already solved. As opposed to cooperation, one team may provide their product to however many of your teams can make use of it, thanks to the low communication requirements of the consumer-provider model.


(Coachpilot note: The consumer-provider model is especially relevant for your organization’s cloud computing services. Using cloud computing, you can ensure that [your workforce can work and communicate no matter where in the world they are](https://communicarets.com/x-as-a-service/). As [remote work becomes more common](https://www.flexjobs.com/blog/post/remote-work-statistics/#:~:text=A%20Gallup%20survey%20in%20June,2021%20to%2081%25%20in%202024.), you may need to assign more teams to provide cloud services to an increasing number of internal consumers.)


Consumer-provider interactions are common between infrastructure teams and other teams. For example, one of your infrastructure teams might develop and maintain the software that other teams in your organization use to communicate with each other in real time. While the other teams offer feedback, your infrastructure team maintains the software on their own, treating the teams that use it as consumers of their own product.


(Coachpilot note: The consumer-provider model has striking similarities to the concept of internal customer service, which is the idea that [customer service principles can be applied within your organization to increase employee satisfaction and effectiveness](https://smallbiztrends.com/2021/07/internal-customer-service.html). In the consumer-provider model, providing teams are responsible for the customer experience of internal software consumers, ideally providing them with a product that makes their jobs easier and incorporating their feedback the same way many organizations make use of customer feedback.)


According to Skelton and Pais, your providing teams must have a clear understanding of the needs of the teams that use their products. The software they produce must be highly polished and easy for teams throughout your organization to use. Otherwise, it will only cause delays as other teams will have to wait on the providing team to troubleshoot and fix bugs. To avoid these kinds of situations, you can encourage the providing team to focus on features that improve the user experience.


(Coachpilot note: As they attempt to improve the internal user experience, [providing teams should focus specifically on creating strong communication channels](https://bootcamp.uxdesign.cc/lets-talk-about-internal-ux-d102c7aac914). By making it easier to access knowledge within their software, providing teams help consuming teams both use the software itself and communicate issues with the providing team.)


To streamline consumer-provider interactions, instruct your providing teams to create guides for how to use their programs and how best to communicate feedback. Using these guides will help your other teams to better understand and use the software products.


(Coachpilot note: Providing teams can use feedback from consumer teams to improve the quality of their software guides. Experts recommend that you [use internal feedback to create FAQs (frequently asked questions) and troubleshooting guides that help address common problems](https://www.altexsoft.com/blog/user-manuals-documentation/) consuming teams encounter with a piece of software. A well-made troubleshooting guide saves time for both teams in a consumer-provider interaction, as it empowers consumer teams to solve their own problems without waiting for assistance from a provider team.)


#### Guidance


The final mode of interaction Skelton and Pais describe is guidance. **Guidance (or as the authors call it, “facilitating”) occurs when one of your teams needs assistance, expertise, or knowledge from another team**. Your guide team focuses on imparting new skills and knowledge to another team, while the other team attempts to learn new skills they can apply to their projects, thereby increasing productivity.


(Coachpilot note: The skill sharing that takes place in guidance interactions can be especially important in [helping get new hires up to speed](https://www.monterail.com/blog/knowledge-sharing-software-development-company). While new hires will also learn from the other members of their teams, you can make use of guidance to speed this process along.)


Guidance should be the default mode for your educating teams and will be most common in interactions involving those teams. However, guidance can occur between any two teams when one team needs specific knowledge that another of your teams has access to.


In a guiding interaction, the guide team does *not* work on the other team’s software. This allows the team receiving guidance to maintain full end-to-end ownership of their products. Because the guide team cannot directly impact the other team’s software, it’s important that you encourage receiving teams to maintain an open mind. When the team receiving guidance is unable to accept help due to pride or other factors, they won’t fully internalize new information, which means your guidance team’s hard work will be wasted.


(Coachpilot note: Recent psychological research corroborates Skelton and Pais’s assertion that open-mindedness impacts a team’s ability to make use of guidance. Studies have shown that [open-mindedness increases a group’s capacity to learn](https://www.frontiersin.org/articles/10.3389/fpsyg.2015.00150/full). Experts theorize that this occurs because open-minded individuals and teams are more able to recognize their own shortcomings, which in turn makes them more receptive to growth.)


Guidance teams typically work with many other teams to increase productivity and sharpen skills across your organization. By providing their outside perspective, guiding teams can help your other teams identify areas for improvement.


(Coachpilot note: One way guidance teams can help sharpen skills is by conducting code reviews, in which they [manually look over another team’s code](https://www.pullrequest.com/blog/benefits-of-code-review-from-an-outside-perspective/). By getting hands-on with another team’s work, they can provide much more detailed feedback and training.)


As Skelton and Pais state, guidance teams can also help identify patterns in interactions among your other teams. For example, they might notice that many teams have the same issues with the code provided by a single niche problem team. They can then present these issues to the niche problem team and, if necessary, present new approaches that might help address them.


(Coachpilot note: To gain an even better perspective on areas for improvement, [teams offering guidance should spend time using the software products of the teams they assist](https://99designs.com/blog/resources/user-testing-web-design/). By using these products, they can better come to understand the user experience, and can more quickly locate specific problems and software shortcomings.)


Exercise: Assess Teams at Your Organization
-------------------------------------------

 Evaluate whether teams at your workplace are set up for success or failure.


