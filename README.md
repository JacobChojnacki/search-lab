# TSP
Implementation of the random search (RS) method and simulated annealing (SA)

### Random Search

<ol>
<li>Determine the initial solution*</li>
<li>As long as the stopping criterion is not met, repeat the following steps:</li>
<ol>
<li>Generate a new solution by randomly swapping two cities in the current solution</li>
<li>If the new solution is better than the current solution, then replace the current solution with the new solution</li>
</ol>
<li>Write out the solution of x</li>
</ol>

* `The initial solution can be generated randomly or by using a deterministic algorithm.`
* `The stopping criterion can be different:` 
<ul>
<li>local minimum reached</li>
<li>calculation time exceeded</li>
<li>exceeded number of iterations since the last improvement</li>
<li>combination of more than one of the above</li>
</ul>

### Simulated Annealing

<ol>
<li>Determine the initial solution x and initial temperature t</li>
<li>Perform x_best <- x</lo>
<li>As long as the stopping criterion is not met, repeat the following steps:</li>
<ol>
<li>Draw a new solution x' from the neighborhood of x</li>
<li>If f(x') < f(x) then x <- x'. Otherwise, execute x <- x' with a probability equal to p(x, x', t). </li>
<li>If f(x) < f(x_best) then execute x_best <- x.</li>
<li>Update t according to the cooling scheme adopted.</li>
</ol>
<li>Write out the solution of x_best</li>
</ol>

* `p(x, x', t) = exp(-(f(x') - f(x))/t)`
#### Cooling schemes:
<ul>
<li>Linear: t <- t - c</li>
<li>Geometric: t <- t * c</li>
<li>Logarithmic: t <- t / (1 + c * t)</li>
</ul>
